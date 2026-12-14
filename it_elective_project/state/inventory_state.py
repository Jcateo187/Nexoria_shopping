"""Admin Inventory CRUD, Marketing Carousel, Endless Scroll, Pagination, and WebSocket Sync State."""

from __future__ import annotations

import asyncio
import csv
import datetime
import io
import math
import time

import reflex as rx

from it_elective_project.models import ActiveCartSummary, InventoryItem, OrderRecord
from it_elective_project.services.observability import log_event
from it_elective_project.services.supabase_client import (
    DEFAULT_CATEGORY_IMAGES,
    FALLBACK_IMAGE_URL,
    create_inventory_item,
    delete_inventory_item,
    delete_order_in_db,
    fetch_all_active_carts_from_db,
    fetch_dashboard_snapshot_async,
    fetch_inventory_items,
    fetch_orders,
    format_inventory_item,
    restore_trashed_inventory_item,
    restore_trashed_order_in_db,
    trash_inventory_item,
    trash_order_in_db,
    update_admin_pin_in_db,
    update_inventory_item,
    update_order_status_in_db,
)
from it_elective_project.state.auth_state import AuthState
from it_elective_project.state.sync_bus import (
    broadcast_live_update,
    build_active_carts_snapshot,
    seed_sync_cache,
)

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
    active_carts: list[ActiveCartSummary] = []
    is_loading: bool = False
    has_loaded_data: bool = False

    # Admin view tab ("inventory" | "archive" | "orders" | "carts" | "trash") & mobile drawer state
    admin_active_tab: str = "inventory"
    mobile_nav_open: bool = False

    # Filtering, Search & Sorting state
    search_query: str = ""
    selected_category: str = "All"
    selected_stock_filter: str = "All"
    inv_sort_by: str = "Newest"
    shop_sort_by: str = "Featured"
    order_status_filter: str = "All"
    order_search_query: str = ""
    order_sort_by: str = "Newest"
    archive_search_query: str = ""
    archive_category: str = "All"
    active_cart_search_query: str = ""

    # Trash Bin & Icon-Only Multi-Select state
    trash_sub_tab: str = "products"
    trash_search_query: str = ""
    trash_page: int = 1
    show_empty_trash_modal: bool = False
    is_emptying_trash: bool = False
    select_mode: bool = False
    selected_item_ids: list[int] = []
    selected_order_ids: list[int] = []
    is_bulk_acting: bool = False

    # Marketing Promo Carousel state
    promo_slide_index: int = 0

    # Endless scrolling state for Nexoria Store (5 rows = 15 cards per batch)
    shop_visible_count: int = SHOP_ENDLESS_BATCH_SIZE
    is_loading_more_shop: bool = False

    # Pagination state for Admin Inventory, Archive, Orders, and Active Carts
    inv_page: int = 1
    archive_page: int = 1
    admin_order_page: int = 1
    active_cart_page: int = 1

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

    # Delete confirmation modal state (Products & Orders)
    show_delete_modal: bool = False
    deleting_item_id: int = 0
    deleting_item_name: str = ""
    deleting_item_sku: str = ""
    deleting_item_is_active: bool = True
    is_saving_item: bool = False
    is_deleting_item: bool = False
    is_mutating: bool = False

    show_delete_order_modal: bool = False
    deleting_order_id: int = 0
    deleting_order_number: str = ""
    is_deleting_order: bool = False

    # Admin Order Details modal state
    show_order_detail_modal: bool = False
    selected_order: OrderRecord = OrderRecord(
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

    # Admin Sign-Up PIN Settings modal state (persisted in Supabase public.app_settings)
    show_admin_pin_modal: bool = False
    pin_current_input: str = ""
    pin_new_input: str = ""
    pin_confirm_input: str = ""
    pin_modal_error: str = ""
    is_saving_pin: bool = False

    # Scoped per-field busy & highlight state (updates ONLY the exact changed number/badge)
    mutating_item_id: int = 0
    mutating_item_action: str = ""
    mutating_stock_tag_will_change: bool = False
    mutating_order_id: int = 0
    mutating_order_action: str = ""
    mutating_order_target_status: str = ""
    stock_changed_ids: list[int] = []
    stock_tag_changed_ids: list[int] = []
    price_changed_ids: list[int] = []
    info_changed_ids: list[int] = []
    status_changed_ids: list[int] = []
    order_status_changed_ids: list[int] = []
    active_cart_changed_user_ids: list[str] = []
    highlight_nonce: int = 0

    # Live Analytics UI loading/error guards (Lesson 7 & 8)
    is_refreshing_analytics: bool = False
    analytics_error: str = ""
    analytics_last_updated: str = ""

    # Backend-only vars (_) — excluded from WebSocket state serialization to keep payloads lean
    _analytics_refresh_running: bool = False
    _last_refresh_ts: float = 0.0
    _last_analytics_fetch_ms: float = 0.0

    # -----------------------------------------------------------------------
    # Marketing Carousel Computed Vars & Controls
    # -----------------------------------------------------------------------

    @rx.var
    def show_initial_skeleton(self) -> bool:
        return (not self.has_loaded_data) or (self.is_loading and len(self.items) == 0)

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
    # Active / Archived, Filtered, Endless Scroll & Paginated Computed Vars
    # -----------------------------------------------------------------------

    @rx.var(cache=True)
    def active_items(self) -> list[InventoryItem]:
        return [i for i in self.items if i["is_active"] and not i["is_trashed"]]

    @rx.var(cache=True)
    def archived_items(self) -> list[InventoryItem]:
        return [i for i in self.items if not i["is_active"] and not i["is_trashed"]]

    @rx.var(cache=True)
    def trashed_items(self) -> list[InventoryItem]:
        return [i for i in self.items if i["is_trashed"]]

    @rx.var(cache=True)
    def active_orders(self) -> list[OrderRecord]:
        return [o for o in self.all_orders if not o["is_trashed"]]

    @rx.var(cache=True)
    def trashed_orders(self) -> list[OrderRecord]:
        return [o for o in self.all_orders if o["is_trashed"]]

    @rx.var(cache=True)
    def trashed_items_count(self) -> int:
        return len(self.trashed_items)

    @rx.var(cache=True)
    def trashed_orders_count(self) -> int:
        return len(self.trashed_orders)

    @rx.var(cache=True)
    def total_trash_count(self) -> int:
        return len(self.trashed_items) + len(self.trashed_orders)

    @rx.var(cache=True)
    def filtered_items(self) -> list[InventoryItem]:
        """Filtered & sorted Active inventory products shown in Admin Inventory tab."""
        q = self.search_query.strip().lower()
        cat = self.selected_category
        s_filter = self.selected_stock_filter

        result: list[InventoryItem] = []
        for item in self.active_items:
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

        if self.inv_sort_by == "Newest":
            result.sort(key=lambda x: x["id"], reverse=True)
        elif self.inv_sort_by == "Oldest":
            result.sort(key=lambda x: x["id"])
        elif self.inv_sort_by == "Stock: Low to High":
            result.sort(key=lambda x: x["stock"])
        elif self.inv_sort_by == "Price: High to Low":
            result.sort(key=lambda x: x["price"], reverse=True)
        return result

    @rx.var(cache=True)
    def inv_total_pages(self) -> int:
        total = len(self.filtered_items)
        return max(1, math.ceil(total / INV_PAGE_SIZE))

    @rx.var(cache=True)
    def paginated_filtered_items(self) -> list[InventoryItem]:
        page = max(1, min(self.inv_page, self.inv_total_pages))
        start = (page - 1) * INV_PAGE_SIZE
        return self.filtered_items[start : start + INV_PAGE_SIZE]

    @rx.var(cache=True)
    def filtered_archived_items(self) -> list[InventoryItem]:
        """Filtered Archived products shown in Admin Archive tab."""
        q = self.archive_search_query.strip().lower()
        cat = self.archive_category

        result: list[InventoryItem] = []
        for item in self.archived_items:
            if cat != "All" and item["category"] != cat:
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

    @rx.var(cache=True)
    def archive_total_pages(self) -> int:
        total = len(self.filtered_archived_items)
        return max(1, math.ceil(total / INV_PAGE_SIZE))

    @rx.var(cache=True)
    def paginated_archived_items(self) -> list[InventoryItem]:
        page = max(1, min(self.archive_page, self.archive_total_pages))
        start = (page - 1) * INV_PAGE_SIZE
        return self.filtered_archived_items[start : start + INV_PAGE_SIZE]

    @rx.var(cache=True)
    def active_shop_items(self) -> list[InventoryItem]:
        q = self.search_query.strip().lower()
        cat = self.selected_category
        s_filter = self.selected_stock_filter

        result: list[InventoryItem] = []
        for item in self.items:
            if not item["is_active"] or item["is_trashed"]:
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

        if self.shop_sort_by == "Newest":
            result.sort(key=lambda x: x["id"], reverse=True)
        elif self.shop_sort_by == "Oldest":
            result.sort(key=lambda x: x["id"])
        elif self.shop_sort_by == "Price: Low to High":
            result.sort(key=lambda x: x["price"])
        elif self.shop_sort_by == "Price: High to Low":
            result.sort(key=lambda x: x["price"], reverse=True)
        elif self.shop_sort_by == "Stock: High to Low":
            result.sort(key=lambda x: x["stock"], reverse=True)
        return result

    @rx.var(cache=True)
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

    @rx.var(cache=True)
    def filtered_admin_orders(self) -> list[OrderRecord]:
        q = self.order_search_query.strip().lower()
        result: list[OrderRecord] = []
        for o in self.active_orders:
            if self.order_status_filter != "All" and o["status"] != self.order_status_filter:
                continue
            if q and (
                q not in o["order_number"].lower()
                and q not in o["customer_name"].lower()
                and q not in o["customer_email"].lower()
                and q not in o["delivery_location"].lower()
                and q not in o["items_summary"].lower()
            ):
                continue
            result.append(o)

        if self.order_sort_by == "Oldest":
            result.sort(key=lambda x: x["id"])
        elif self.order_sort_by == "Highest Total":
            result.sort(key=lambda x: x["total_amount"], reverse=True)
        elif self.order_sort_by == "Lowest Total":
            result.sort(key=lambda x: x["total_amount"])
        else:
            result.sort(key=lambda x: x["id"], reverse=True)
        return result

    @rx.var(cache=True)
    def filtered_trashed_items(self) -> list[InventoryItem]:
        q = self.trash_search_query.strip().lower()
        result = [
            i
            for i in self.trashed_items
            if not q
            or q in i["name"].lower()
            or q in i["sku"].lower()
            or q in i["category"].lower()
        ]
        result.sort(key=lambda x: x["id"], reverse=True)
        return result

    @rx.var(cache=True)
    def filtered_trashed_orders(self) -> list[OrderRecord]:
        q = self.trash_search_query.strip().lower()
        result = [
            o
            for o in self.trashed_orders
            if not q
            or q in o["order_number"].lower()
            or q in o["customer_name"].lower()
            or q in o["customer_email"].lower()
            or q in o["items_summary"].lower()
        ]
        result.sort(key=lambda x: x["id"], reverse=True)
        return result

    @rx.var(cache=True)
    def trash_total_pages(self) -> int:
        total = (
            len(self.filtered_trashed_items)
            if self.trash_sub_tab == "products"
            else len(self.filtered_trashed_orders)
        )
        return max(1, math.ceil(total / INV_PAGE_SIZE))

    @rx.var(cache=True)
    def paginated_trashed_items(self) -> list[InventoryItem]:
        page = max(1, min(self.trash_page, self.trash_total_pages))
        start = (page - 1) * INV_PAGE_SIZE
        return self.filtered_trashed_items[start : start + INV_PAGE_SIZE]

    @rx.var(cache=True)
    def paginated_trashed_orders(self) -> list[OrderRecord]:
        page = max(1, min(self.trash_page, self.trash_total_pages))
        start = (page - 1) * INV_PAGE_SIZE
        return self.filtered_trashed_orders[start : start + INV_PAGE_SIZE]

    @rx.var(cache=True)
    def selected_count(self) -> int:
        if self.admin_active_tab == "orders" or (
            self.admin_active_tab == "trash" and self.trash_sub_tab == "orders"
        ):
            return len(self.selected_order_ids)
        return len(self.selected_item_ids)

    @rx.var(cache=True)
    def is_all_current_page_selected(self) -> bool:
        if self.admin_active_tab == "inventory":
            page_ids = [i["id"] for i in self.paginated_filtered_items]
            return bool(page_ids) and all(pid in self.selected_item_ids for pid in page_ids)
        if self.admin_active_tab == "archive":
            page_ids = [i["id"] for i in self.paginated_archived_items]
            return bool(page_ids) and all(pid in self.selected_item_ids for pid in page_ids)
        if self.admin_active_tab == "orders":
            page_ids = [o["id"] for o in self.paginated_admin_orders]
            return bool(page_ids) and all(pid in self.selected_order_ids for pid in page_ids)
        if self.admin_active_tab == "trash":
            if self.trash_sub_tab == "products":
                page_ids = [i["id"] for i in self.paginated_trashed_items]
                return bool(page_ids) and all(pid in self.selected_item_ids for pid in page_ids)
            page_ids = [o["id"] for o in self.paginated_trashed_orders]
            return bool(page_ids) and all(pid in self.selected_order_ids for pid in page_ids)
        return False

    @rx.var(cache=True)
    def admin_order_total_pages(self) -> int:
        total = len(self.filtered_admin_orders)
        return max(1, math.ceil(total / ADMIN_ORDER_PAGE_SIZE))

    @rx.var(cache=True)
    def paginated_admin_orders(self) -> list[OrderRecord]:
        page = max(1, min(self.admin_order_page, self.admin_order_total_pages))
        start = (page - 1) * ADMIN_ORDER_PAGE_SIZE
        return self.filtered_admin_orders[start : start + ADMIN_ORDER_PAGE_SIZE]

    @rx.var(cache=True)
    def filtered_active_carts(self) -> list[ActiveCartSummary]:
        q = self.active_cart_search_query.strip().lower()
        if not q:
            return self.active_carts
        return [
            c
            for c in self.active_carts
            if q in c["full_name"].lower()
            or q in c["username"].lower()
            or q in c["email"].lower()
            or q in c["delivery_location"].lower()
            or q in c["items_summary"].lower()
        ]

    @rx.var(cache=True)
    def active_cart_total_pages(self) -> int:
        total = len(self.filtered_active_carts)
        return max(1, math.ceil(total / ADMIN_ORDER_PAGE_SIZE))

    @rx.var(cache=True)
    def paginated_active_carts(self) -> list[ActiveCartSummary]:
        page = max(1, min(self.active_cart_page, self.active_cart_total_pages))
        start = (page - 1) * ADMIN_ORDER_PAGE_SIZE
        return self.filtered_active_carts[start : start + ADMIN_ORDER_PAGE_SIZE]

    @rx.var(cache=True)
    def active_carts_count(self) -> int:
        return len(self.active_carts)

    @rx.var(cache=True)
    def active_carts_total_value_fmt(self) -> str:
        val = sum(c["total_amount"] for c in self.active_carts)
        return f"₱{val:,.2f}"

    # -----------------------------------------------------------------------
    # KPI Computed Vars (Cached for minimal WebSocket & CPU overhead)
    # -----------------------------------------------------------------------

    @rx.var(cache=True)
    def total_sku_count(self) -> int:
        return len(self.active_items) + len(self.archived_items)

    @rx.var(cache=True)
    def active_sku_count(self) -> int:
        return len(self.active_items)

    @rx.var(cache=True)
    def archived_sku_count(self) -> int:
        return len(self.archived_items)

    @rx.var(cache=True)
    def total_units_in_stock(self) -> int:
        return sum(i["stock"] for i in self.active_items)

    @rx.var(cache=True)
    def total_inventory_value_fmt(self) -> str:
        total_val = sum(i["price"] * i["stock"] for i in self.active_items)
        return f"₱{total_val:,.2f}"

    @rx.var(cache=True)
    def low_stock_count(self) -> int:
        return sum(1 for i in self.active_items if i["stock_tag"] in ("Low Stock", "Out of Stock"))

    @rx.var(cache=True)
    def over_stock_count(self) -> int:
        return sum(1 for i in self.active_items if i["stock_tag"] == "Over-Stock")

    @rx.var(cache=True)
    def optimal_stock_count(self) -> int:
        return sum(1 for i in self.active_items if i["stock_tag"] == "Optimal Stock")

    @rx.var(cache=True)
    def out_of_stock_count(self) -> int:
        return sum(1 for i in self.active_items if i["stock_tag"] == "Out of Stock")

    @rx.var(cache=True)
    def total_orders_count(self) -> int:
        return len(self.active_orders)

    @rx.var(cache=True)
    def pending_orders_count(self) -> int:
        return sum(1 for o in self.active_orders if o["status"] == "Pending")

    @rx.var(cache=True)
    def processing_orders_count(self) -> int:
        return sum(1 for o in self.active_orders if o["status"] == "Processing")

    @rx.var(cache=True)
    def completed_orders_count(self) -> int:
        return sum(1 for o in self.active_orders if o["status"] == "Completed")

    @rx.var(cache=True)
    def cancelled_orders_count(self) -> int:
        return sum(1 for o in self.active_orders if o["status"] == "Cancelled")

    @rx.var(cache=True)
    def total_revenue_fmt(self) -> str:
        rev = sum(o["total_amount"] for o in self.active_orders if o["status"] != "Cancelled")
        return f"₱{rev:,.2f}"

    @rx.var(cache=True)
    def completed_revenue_fmt(self) -> str:
        rev = sum(o["total_amount"] for o in self.active_orders if o["status"] == "Completed")
        return f"₱{rev:,.2f}"

    @rx.var(cache=True)
    def pending_revenue_fmt(self) -> str:
        rev = sum(
            o["total_amount"]
            for o in self.active_orders
            if o["status"] in ("Pending", "Processing")
        )
        return f"₱{rev:,.2f}"

    # -----------------------------------------------------------------------
    # Reactive Recharts Analytics Datasets (Cached & Auto-Synced on Mutations)
    # -----------------------------------------------------------------------

    @rx.var(cache=True)
    def category_stock_chart_data(self) -> list[dict[str, str | int | float]]:
        """Live total stock units & inventory value grouped by product category."""
        buckets: dict[str, dict[str, int | float]] = {
            cat: {"stock": 0, "skus": 0, "value": 0.0}
            for cat in CATEGORIES
            if cat != "All"
        }
        for item in self.active_items:
            cat = item["category"]
            if cat not in buckets:
                buckets[cat] = {"stock": 0, "skus": 0, "value": 0.0}
            buckets[cat]["stock"] = int(buckets[cat]["stock"]) + int(item["stock"])
            buckets[cat]["skus"] = int(buckets[cat]["skus"]) + 1
            buckets[cat]["value"] = round(
                float(buckets[cat]["value"]) + float(item["price"]) * int(item["stock"]), 2
            )
        return [
            {
                "category": cat,
                "stock": int(vals["stock"]),
                "skus": int(vals["skus"]),
                "value": round(float(vals["value"]), 2),
            }
            for cat, vals in buckets.items()
        ]

    @rx.var(cache=True)
    def stock_health_chart_data(self) -> list[dict[str, str | int]]:
        """Live stock tag distribution for Donut/Pie visualization."""
        low_only = sum(1 for i in self.active_items if i["stock_tag"] == "Low Stock")
        raw = [
            {"name": "Optimal", "value": self.optimal_stock_count, "fill": "#10B981"},
            {"name": "Low Stock", "value": low_only, "fill": "#F59E0B"},
            {"name": "Over-Stock", "value": self.over_stock_count, "fill": "#8B5CF6"},
            {"name": "Out of Stock", "value": self.out_of_stock_count, "fill": "#EF4444"},
        ]
        return [entry for entry in raw if int(entry["value"]) > 0]

    @rx.var(cache=True)
    def order_status_chart_data(self) -> list[dict[str, str | int | float]]:
        """Live order volume & gross COD amount grouped by fulfillment stage."""
        stages = [
            ("Pending", "#F59E0B"),
            ("Processing", "#3B82F6"),
            ("Completed", "#10B981"),
            ("Cancelled", "#EF4444"),
        ]
        out: list[dict[str, str | int | float]] = []
        for stage, color in stages:
            matched = [o for o in self.active_orders if o["status"] == stage]
            out.append(
                {
                    "status": stage,
                    "orders": len(matched),
                    "revenue": round(sum(o["total_amount"] for o in matched), 2),
                    "fill": color,
                }
            )
        return out

    @rx.var(cache=True)
    def revenue_trend_chart_data(self) -> list[dict[str, str | int | float]]:
        """Live chronological daily COD revenue & order count trend."""
        by_day: dict[str, dict[str, int | float | str]] = {}
        for o in sorted(self.active_orders, key=lambda x: x["id"]):
            if o["status"] == "Cancelled":
                continue
            raw_ts = str(o.get("created_at") or "")
            day_key = raw_ts[:10] if len(raw_ts) >= 10 else "Recent"
            try:
                dt = datetime.datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).astimezone()
                day_key = dt.strftime("%Y-%m-%d")
                label = dt.strftime("%b %d")
            except Exception:
                label = day_key
            bucket = by_day.setdefault(day_key, {"date": label, "revenue": 0.0, "orders": 0})
            bucket["revenue"] = round(float(bucket["revenue"]) + float(o["total_amount"]), 2)
            bucket["orders"] = int(bucket["orders"]) + 1
        return [
            {
                "date": str(by_day[k]["date"]),
                "revenue": round(float(by_day[k]["revenue"]), 2),
                "orders": int(by_day[k]["orders"]),
            }
            for k in sorted(by_day.keys())[-10:]
        ]

    @rx.event(background=True)
    async def sync_analytics_background(self):
        """Non-blocking background refresh via `httpx.AsyncClient` with `async with self:` locking."""
        async with self:
            if self._analytics_refresh_running:
                return
            self._analytics_refresh_running = True
            self.is_refreshing_analytics = True
            self.analytics_error = ""

        try:
            fresh_items, fresh_orders, elapsed_ms = await fetch_dashboard_snapshot_async()
            db_carts, _ = await asyncio.to_thread(fetch_all_active_carts_from_db, fresh_items)
            async with self:
                self.items = fresh_items
                self.all_orders = fresh_orders
                self.active_carts = build_active_carts_snapshot(fresh_items, db_carts)
                self.has_loaded_data = True
                self._last_refresh_ts = time.monotonic()
                self._last_analytics_fetch_ms = elapsed_ms
                self.analytics_last_updated = datetime.datetime.now().strftime("%I:%M:%S %p").lstrip("0")
                seed_sync_cache(items=fresh_items, orders=fresh_orders)
                self._clamp_pages()
            log_event(
                "info",
                "analytics_background_sync_ok",
                items=len(fresh_items),
                orders=len(fresh_orders),
                latency_ms=elapsed_ms,
            )
        except Exception as exc:
            log_event("error", "analytics_background_sync_failed", error=str(exc))
            async with self:
                self.analytics_error = "Could not refresh live analytics. Please retry."
        finally:
            async with self:
                self.is_refreshing_analytics = False
                self._analytics_refresh_running = False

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

    def next_archive_page(self) -> None:
        if self.archive_page < self.archive_total_pages:
            self.archive_page += 1

    def prev_archive_page(self) -> None:
        if self.archive_page > 1:
            self.archive_page -= 1

    def next_admin_order_page(self) -> None:
        if self.admin_order_page < self.admin_order_total_pages:
            self.admin_order_page += 1

    def prev_admin_order_page(self) -> None:
        if self.admin_order_page > 1:
            self.admin_order_page -= 1

    def next_active_cart_page(self) -> None:
        if self.active_cart_page < self.active_cart_total_pages:
            self.active_cart_page += 1

    def prev_active_cart_page(self) -> None:
        if self.active_cart_page > 1:
            self.active_cart_page -= 1

    def next_trash_page(self) -> None:
        if self.trash_page < self.trash_total_pages:
            self.trash_page += 1

    def prev_trash_page(self) -> None:
        if self.trash_page > 1:
            self.trash_page -= 1

    def set_admin_active_tab(self, tab: str) -> None:
        self.admin_active_tab = tab
        self.mobile_nav_open = False
        self.selected_item_ids = []
        self.selected_order_ids = []

    def open_trash_view(self) -> None:
        self.admin_active_tab = "trash"
        self.mobile_nav_open = False
        self.selected_item_ids = []
        self.selected_order_ids = []
        self.trash_page = 1

    def open_analytics_tab(self):
        self.admin_active_tab = "analytics"
        self.mobile_nav_open = False
        self.selected_item_ids = []
        self.selected_order_ids = []
        return InventoryState.sync_analytics_background

    def set_trash_sub_tab(self, tab: str) -> None:
        self.trash_sub_tab = tab
        self.trash_page = 1
        self.selected_item_ids = []
        self.selected_order_ids = []

    def set_trash_search_query(self, val: str) -> None:
        self.trash_search_query = val
        self.trash_page = 1

    def clear_trash_search_query(self) -> None:
        self.trash_search_query = ""
        self.trash_page = 1

    def set_inv_sort_by(self, val: str) -> None:
        self.inv_sort_by = val
        self.inv_page = 1

    def set_order_sort_by(self, val: str) -> None:
        self.order_sort_by = val
        self.admin_order_page = 1

    def clear_search_query(self) -> None:
        self.search_query = ""
        self.inv_page = 1
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE

    def clear_archive_search_query(self) -> None:
        self.archive_search_query = ""
        self.archive_page = 1

    def clear_order_search_query(self) -> None:
        self.order_search_query = ""
        self.admin_order_page = 1

    def clear_active_cart_search_query(self) -> None:
        self.active_cart_search_query = ""
        self.active_cart_page = 1

    def toggle_select_mode(self) -> None:
        self.select_mode = not self.select_mode
        if not self.select_mode:
            self.selected_item_ids = []
            self.selected_order_ids = []

    def clear_selections(self) -> None:
        self.selected_item_ids = []
        self.selected_order_ids = []

    def toggle_select_item(self, item_id: int) -> None:
        if item_id in self.selected_item_ids:
            self.selected_item_ids = [x for x in self.selected_item_ids if x != item_id]
        else:
            self.selected_item_ids = [*self.selected_item_ids, item_id]

    def toggle_select_order(self, order_id: int) -> None:
        if order_id in self.selected_order_ids:
            self.selected_order_ids = [x for x in self.selected_order_ids if x != order_id]
        else:
            self.selected_order_ids = [*self.selected_order_ids, order_id]

    def toggle_select_all_current_page(self) -> None:
        if self.admin_active_tab == "inventory":
            page_ids = [i["id"] for i in self.paginated_filtered_items]
            if page_ids and all(pid in self.selected_item_ids for pid in page_ids):
                self.selected_item_ids = [x for x in self.selected_item_ids if x not in page_ids]
            else:
                self.selected_item_ids = list(dict.fromkeys([*self.selected_item_ids, *page_ids]))
        elif self.admin_active_tab == "archive":
            page_ids = [i["id"] for i in self.paginated_archived_items]
            if page_ids and all(pid in self.selected_item_ids for pid in page_ids):
                self.selected_item_ids = [x for x in self.selected_item_ids if x not in page_ids]
            else:
                self.selected_item_ids = list(dict.fromkeys([*self.selected_item_ids, *page_ids]))
        elif self.admin_active_tab == "orders":
            page_ids = [o["id"] for o in self.paginated_admin_orders]
            if page_ids and all(pid in self.selected_order_ids for pid in page_ids):
                self.selected_order_ids = [x for x in self.selected_order_ids if x not in page_ids]
            else:
                self.selected_order_ids = list(dict.fromkeys([*self.selected_order_ids, *page_ids]))
        elif self.admin_active_tab == "trash":
            if self.trash_sub_tab == "products":
                page_ids = [i["id"] for i in self.paginated_trashed_items]
                if page_ids and all(pid in self.selected_item_ids for pid in page_ids):
                    self.selected_item_ids = [x for x in self.selected_item_ids if x not in page_ids]
                else:
                    self.selected_item_ids = list(dict.fromkeys([*self.selected_item_ids, *page_ids]))
            else:
                page_ids = [o["id"] for o in self.paginated_trashed_orders]
                if page_ids and all(pid in self.selected_order_ids for pid in page_ids):
                    self.selected_order_ids = [x for x in self.selected_order_ids if x not in page_ids]
                else:
                    self.selected_order_ids = list(dict.fromkeys([*self.selected_order_ids, *page_ids]))

    def jump_to_inventory_all(self) -> None:
        self.admin_active_tab = "inventory"
        self.selected_stock_filter = "All"
        self.inv_page = 1
        self.mobile_nav_open = False
        self.selected_item_ids = []
        self.selected_order_ids = []

    def jump_to_low_stock(self) -> None:
        self.admin_active_tab = "inventory"
        self.selected_stock_filter = "Low Stock"
        self.inv_page = 1
        self.mobile_nav_open = False
        self.selected_item_ids = []
        self.selected_order_ids = []

    def jump_to_pending_orders(self) -> None:
        self.admin_active_tab = "orders"
        self.order_status_filter = "All"
        self.admin_order_page = 1
        self.mobile_nav_open = False
        self.selected_item_ids = []
        self.selected_order_ids = []

    def jump_to_active_carts(self) -> None:
        self.admin_active_tab = "carts"
        self.active_cart_page = 1
        self.mobile_nav_open = False
        self.selected_item_ids = []
        self.selected_order_ids = []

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

    def set_shop_sort_by(self, val: str) -> None:
        self.shop_sort_by = val
        self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE

    def set_archive_search_query(self, val: str) -> None:
        self.archive_search_query = val
        self.archive_page = 1

    def set_archive_category(self, val: str) -> None:
        self.archive_category = val
        self.archive_page = 1

    def set_order_status_filter(self, val: str) -> None:
        self.order_status_filter = val
        self.admin_order_page = 1

    def set_order_search_query(self, val: str) -> None:
        self.order_search_query = val
        self.admin_order_page = 1

    def set_active_cart_search_query(self, val: str) -> None:
        self.active_cart_search_query = val
        self.active_cart_page = 1

    def reset_filters(self) -> None:
        self.search_query = ""
        self.selected_category = "All"
        self.selected_stock_filter = "All"
        self.shop_sort_by = "Featured"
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
    # Data Loading & Sub-0.5s Real-Time WebSocket Sync
    # -----------------------------------------------------------------------

    def _clamp_pages(self) -> None:
        if self.inv_page > self.inv_total_pages:
            self.inv_page = self.inv_total_pages
        if self.archive_page > self.archive_total_pages:
            self.archive_page = self.archive_total_pages
        if self.admin_order_page > self.admin_order_total_pages:
            self.admin_order_page = self.admin_order_total_pages
        if self.active_cart_page > self.active_cart_total_pages:
            self.active_cart_page = self.active_cart_total_pages
        if self.trash_page > self.trash_total_pages:
            self.trash_page = self.trash_total_pages

    def refresh_from_postgrest(self) -> None:
        self.items = fetch_inventory_items()
        self.all_orders = fetch_orders()
        db_carts, _ = fetch_all_active_carts_from_db(self.items)
        self.active_carts = build_active_carts_snapshot(self.items, db_carts)
        self.has_loaded_data = True
        seed_sync_cache(items=self.items, orders=self.all_orders)
        self._clamp_pages()

    async def async_refresh_from_postgrest(self) -> tuple[list[InventoryItem], list[OrderRecord]]:
        """Non-blocking parallel fetch from Supabase PostgREST."""
        fresh_items, fresh_orders = await asyncio.gather(
            asyncio.to_thread(fetch_inventory_items),
            asyncio.to_thread(fetch_orders),
        )
        db_carts, _ = await asyncio.to_thread(fetch_all_active_carts_from_db, fresh_items)
        self.items = fresh_items
        self.all_orders = fresh_orders
        self.active_carts = build_active_carts_snapshot(fresh_items, db_carts)
        self.has_loaded_data = True
        self._last_refresh_ts = time.monotonic()
        self.analytics_last_updated = datetime.datetime.now().strftime("%I:%M:%S %p").lstrip("0")
        seed_sync_cache(items=fresh_items, orders=fresh_orders)
        self._clamp_pages()
        return fresh_items, fresh_orders

    async def load_inventory_and_orders(self):
        if not self.has_loaded_data:
            self.is_loading = True
            self.shop_visible_count = SHOP_ENDLESS_BATCH_SIZE
            yield
        await self.async_refresh_from_postgrest()
        self.is_loading = False

    @staticmethod
    def _diff_item_fields(
        prev_items: list[InventoryItem],
        fresh_items: list[InventoryItem],
    ) -> tuple[list[int], list[int], list[int], list[int], list[int]]:
        """Compute exact per-field changed item IDs: (stock, stock_tag, price, info, status)."""
        prev_by_id = {i["id"]: i for i in prev_items}
        stock_ids: list[int] = []
        tag_ids: list[int] = []
        price_ids: list[int] = []
        info_ids: list[int] = []
        status_ids: list[int] = []
        for item in fresh_items:
            iid = item["id"]
            old = prev_by_id.get(iid)
            if old is None:
                info_ids.append(iid)
                continue
            if old["stock"] != item["stock"]:
                stock_ids.append(iid)
            if old["stock_tag"] != item["stock_tag"]:
                tag_ids.append(iid)
            if old["price"] != item["price"]:
                price_ids.append(iid)
            if (
                old["name"] != item["name"]
                or old["sku"] != item["sku"]
                or old["category"] != item["category"]
                or old["description"] != item["description"]
                or old["image_url"] != item["image_url"]
            ):
                info_ids.append(iid)
            if old["is_active"] != item["is_active"] or old["is_trashed"] != item["is_trashed"]:
                status_ids.append(iid)
        return stock_ids, tag_ids, price_ids, info_ids, status_ids

    def _apply_field_highlights(
        self,
        stock_ids: list[int] | None = None,
        tag_ids: list[int] | None = None,
        price_ids: list[int] | None = None,
        info_ids: list[int] | None = None,
        status_ids: list[int] | None = None,
        order_status_ids: list[int] | None = None,
    ) -> int:
        """Set only the exact changed field IDs and return a fresh fade nonce (0 if nothing changed)."""
        s_ids = stock_ids or []
        t_ids = tag_ids or []
        p_ids = price_ids or []
        i_ids = info_ids or []
        a_ids = status_ids or []
        o_ids = order_status_ids or []
        if not (s_ids or t_ids or p_ids or i_ids or a_ids or o_ids):
            return 0
        self.stock_changed_ids = s_ids
        self.stock_tag_changed_ids = t_ids
        self.price_changed_ids = p_ids
        self.info_changed_ids = i_ids
        self.status_changed_ids = a_ids
        self.order_status_changed_ids = o_ids
        self.highlight_nonce += 1
        return self.highlight_nonce

    @rx.event(background=True)
    async def fade_focused_highlights(self, nonce: int) -> None:
        """Clear exact per-field highlights after 1.5s without affecting newer updates."""
        await asyncio.sleep(1.5)
        async with self:
            if self.highlight_nonce == nonce:
                self.stock_changed_ids = []
                self.stock_tag_changed_ids = []
                self.price_changed_ids = []
                self.info_changed_ids = []
                self.status_changed_ids = []
                self.order_status_changed_ids = []
                self.active_cart_changed_user_ids = []
                from it_elective_project.state.cart_state import CartState

                cart_state = await self.get_state(CartState)
                cart_state.cart_qty_changed_ids = []
                cart_state.cart_price_changed_ids = []

    # -----------------------------------------------------------------------
    # Admin Inventory CRUD Operations
    # -----------------------------------------------------------------------

    async def _require_admin(self) -> bool:
        auth = await self.get_state(AuthState)
        return auth.is_authenticated and auth.current_role == "admin"

    def open_create_modal(self) -> None:
        self.is_edit_mode = False
        self.editing_item_id = 0
        max_id = max((i["id"] for i in self.items), default=0)
        self.form_sku = f"NX-{max_id + 1001}"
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

    async def save_inventory_item(self, form_data: dict[str, str] | None = None):
        if self.is_saving_item:
            return
        if not await self._require_admin():
            yield rx.toast.error("Admin privileges required.")
            return

        if isinstance(form_data, dict):
            for field_name in (
                "form_sku",
                "form_name",
                "form_description",
                "form_price",
                "form_stock",
                "form_low_threshold",
                "form_over_threshold",
            ):
                if field_name in form_data:
                    setattr(self, field_name, str(form_data.get(field_name) or ""))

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
            prev_items = list(self.items)
            self.mutating_item_id = self.editing_item_id
            self.mutating_item_action = "edit"
            yield
            updated, msg = await asyncio.to_thread(
                update_inventory_item, self.editing_item_id, payload
            )
            self.is_saving_item = False
            self.mutating_item_id = 0
            self.mutating_item_action = ""
            if not updated and ("Failed" in msg or "conflict" in msg):
                self.form_error = msg
                yield rx.toast.error(msg)
                return
            replacement = updated or format_inventory_item({"id": self.editing_item_id, **payload})
            self.items = [
                replacement if i["id"] == self.editing_item_id else i for i in self.items
            ]
            self.show_item_modal = False
            self._clamp_pages()
            s_ids, t_ids, p_ids, i_ids, a_ids = self._diff_item_fields(prev_items, self.items)
            fade_nonce = self._apply_field_highlights(
                stock_ids=s_ids,
                tag_ids=t_ids,
                price_ids=p_ids,
                info_ids=i_ids,
                status_ids=a_ids,
            )
            broadcast_live_update(items=self.items)
            if fade_nonce:
                yield [
                    rx.toast.success(f"Updated '{name}'."),
                    InventoryState.fade_focused_highlights(fade_nonce),
                ]
            else:
                yield rx.toast.success(f"Updated '{name}'.")
        else:
            created, msg = await asyncio.to_thread(create_inventory_item, payload)
            self.is_saving_item = False
            if not created:
                self.form_error = msg
                yield rx.toast.error(msg)
                return
            self.items = [*self.items, created]
            self.show_item_modal = False
            self._clamp_pages()
            fade_nonce = self._apply_field_highlights(info_ids=[created["id"]])
            broadcast_live_update(items=self.items)
            yield [
                rx.toast.success(f"Added '{name}'."),
                InventoryState.fade_focused_highlights(fade_nonce),
            ]

    async def quick_adjust_stock(self, item_id: int, delta: int):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((i for i in self.items if i["id"] == item_id), None)
        if not target:
            yield rx.toast.error("Item not found.")
            return

        new_stock = max(0, target["stock"] + delta)
        optimistic_item = format_inventory_item({**target, "stock": new_stock})
        tag_changed = optimistic_item["stock_tag"] != target["stock_tag"]
        # Update ONLY the stock number (and stock tag ONLY if it actually changed)
        self.items = [optimistic_item if i["id"] == item_id else i for i in self.items]
        self.mutating_item_id = item_id
        self.mutating_item_action = "stock"
        self.mutating_stock_tag_will_change = tag_changed
        broadcast_live_update(items=self.items)
        yield

        updated, msg = await asyncio.to_thread(update_inventory_item, item_id, {"stock": new_stock})
        self.mutating_item_id = 0
        self.mutating_item_action = ""
        self.mutating_stock_tag_will_change = False
        if updated is None and "Failed" in msg:
            await self.async_refresh_from_postgrest()
            broadcast_live_update(items=self.items)
            yield rx.toast.error(msg)
            return

        final_item = updated or optimistic_item
        self.items = [final_item if i["id"] == item_id else i for i in self.items]
        seed_sync_cache(items=self.items)
        fade_nonce = self._apply_field_highlights(
            stock_ids=[item_id],
            tag_ids=[item_id] if final_item["stock_tag"] != target["stock_tag"] else [],
        )
        yield [
            rx.toast.success(
                f"{target['name']}: {new_stock} in stock ({final_item['stock_tag']})."
            ),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    async def _set_item_active_state(self, item_id: int, new_active: bool):
        """Internal helper for archiving or restoring a single product with scoped status loading & WebSocket push."""
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((i for i in self.items if i["id"] == item_id), None)
        if not target:
            yield rx.toast.error("Item not found.")
            return

        self.mutating_item_id = item_id
        self.mutating_item_action = "restore" if new_active else "archive"
        yield

        updated, msg = await asyncio.to_thread(
            update_inventory_item, item_id, {"is_active": new_active}
        )
        self.mutating_item_id = 0
        self.mutating_item_action = ""
        if "Failed" in msg:
            await self.async_refresh_from_postgrest()
            yield rx.toast.error(msg)
            return

        final_item = updated or format_inventory_item({**target, "is_active": new_active})
        self.items = [final_item if i["id"] == item_id else i for i in self.items]
        self._clamp_pages()
        fade_nonce = self._apply_field_highlights(status_ids=[item_id])
        broadcast_live_update(items=self.items)

        if new_active:
            yield [
                rx.toast.success(f"Restored '{target['name']}' to Active Inventory & Storefront."),
                InventoryState.fade_focused_highlights(fade_nonce),
            ]
        else:
            yield [
                rx.toast.info(f"Archived '{target['name']}' — moved to Archive & hidden from Store."),
                InventoryState.fade_focused_highlights(fade_nonce),
            ]

    async def archive_item(self, item_id: int):
        """Archive a product so it moves to the Archive tab and disappears from the live Storefront."""
        async for ev in self._set_item_active_state(item_id, False):
            yield ev

    async def restore_item(self, item_id: int):
        """Restore an archived product back to Active Inventory and the live Storefront."""
        async for ev in self._set_item_active_state(item_id, True):
            yield ev

    async def toggle_item_active_status(self, item_id: int):
        target = next((i for i in self.items if i["id"] == item_id), None)
        if not target:
            yield rx.toast.error("Item not found.")
            return
        async for ev in self._set_item_active_state(item_id, not target["is_active"]):
            yield ev

    def confirm_delete_item(self, item: InventoryItem) -> None:
        self.deleting_item_id = item["id"]
        self.deleting_item_name = item["name"]
        self.deleting_item_sku = item["sku"]
        self.deleting_item_is_active = bool(item["is_active"])
        self.show_delete_modal = True

    async def archive_from_delete_modal(self):
        """Safe alternative inside the Delete modal: archive the active product instead of deleting it."""
        target_id = self.deleting_item_id
        self.show_delete_modal = False
        self.deleting_item_id = 0
        if target_id <= 0:
            return
        async for ev in self._set_item_active_state(target_id, False):
            yield ev

    async def execute_delete_item(self):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        if self.deleting_item_id <= 0:
            self.show_delete_modal = False
            yield rx.toast.warning("No item selected.")
            return

        target_id = self.deleting_item_id
        item_name = self.deleting_item_name
        self.is_deleting_item = True
        self.mutating_item_id = target_id
        self.mutating_item_action = "delete"
        yield

        ok, msg = await asyncio.to_thread(delete_inventory_item, target_id)
        self.is_deleting_item = False
        self.mutating_item_id = 0
        self.mutating_item_action = ""
        self.show_delete_modal = False
        self.deleting_item_id = 0

        if not ok:
            yield rx.toast.error(msg)
            return

        self.items = [i for i in self.items if i["id"] != target_id]
        self._clamp_pages()
        broadcast_live_update(items=self.items)
        yield rx.toast.success(f"Deleted '{item_name}'.")

    async def change_order_status(self, order_id: int, new_status: str):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        self.mutating_order_id = order_id
        self.mutating_order_action = "status"
        self.mutating_order_target_status = new_status
        yield

        ok, msg = await asyncio.to_thread(update_order_status_in_db, order_id, new_status)
        if not ok:
            self.mutating_order_id = 0
            self.mutating_order_action = ""
            self.mutating_order_target_status = ""
            yield rx.toast.error(msg)
            return

        prev_items = list(self.items)
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        if self.show_order_detail_modal and self.selected_order["id"] == order_id:
            updated_sel = next((o for o in fresh_orders if o["id"] == order_id), None)
            if updated_sel:
                self.selected_order = updated_sel
        s_ids, t_ids, _, _, _ = self._diff_item_fields(prev_items, fresh_items)
        self.mutating_order_id = 0
        self.mutating_order_action = ""
        self.mutating_order_target_status = ""
        fade_nonce = self._apply_field_highlights(
            stock_ids=s_ids,
            tag_ids=t_ids,
            order_status_ids=[order_id],
        )
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield [
            rx.toast.success(msg),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    def confirm_delete_order(self, order: OrderRecord) -> None:
        self.deleting_order_id = order["id"]
        self.deleting_order_number = order["order_number"]
        self.show_delete_order_modal = True

    def set_show_delete_order_modal(self, val: bool) -> None:
        self.show_delete_order_modal = val

    async def execute_delete_order(self):
        target_id = self.deleting_order_id
        self.show_delete_order_modal = False
        self.deleting_order_id = 0
        if target_id <= 0:
            return
        async for ev in self.delete_admin_order(target_id):
            yield ev

    def open_order_detail(self, order: OrderRecord) -> None:
        self.selected_order = order
        self.show_order_detail_modal = True

    def set_show_order_detail_modal(self, val: bool) -> None:
        self.show_order_detail_modal = val

    # -----------------------------------------------------------------------
    # Admin Sign-Up PIN Settings (Persisted in Supabase public.app_settings)
    # -----------------------------------------------------------------------

    def open_admin_pin_modal(self) -> None:
        self.pin_current_input = ""
        self.pin_new_input = ""
        self.pin_confirm_input = ""
        self.pin_modal_error = ""
        self.show_admin_pin_modal = True
        self.mobile_nav_open = False

    def set_show_admin_pin_modal(self, val: bool) -> None:
        self.show_admin_pin_modal = val

    def set_pin_current_input(self, val: str) -> None:
        self.pin_current_input = val
        self.pin_modal_error = ""

    def set_pin_new_input(self, val: str) -> None:
        self.pin_new_input = val
        self.pin_modal_error = ""

    def set_pin_confirm_input(self, val: str) -> None:
        self.pin_confirm_input = val
        self.pin_modal_error = ""

    async def save_new_admin_pin(self, form_data: dict[str, str] | None = None):
        if self.is_saving_pin:
            return
        if not await self._require_admin():
            yield rx.toast.error("Admin privileges required.")
            return

        if isinstance(form_data, dict):
            if "pin_current_input" in form_data:
                self.pin_current_input = str(form_data.get("pin_current_input") or "")
            if "pin_new_input" in form_data:
                self.pin_new_input = str(form_data.get("pin_new_input") or "")
            if "pin_confirm_input" in form_data:
                self.pin_confirm_input = str(form_data.get("pin_confirm_input") or "")

        if not self.pin_current_input.strip():
            self.pin_modal_error = "Enter the current Admin PIN."
            return
        if self.pin_new_input.strip() != self.pin_confirm_input.strip():
            self.pin_modal_error = "New PIN and confirmation do not match."
            return

        self.is_saving_pin = True
        self.pin_modal_error = ""
        yield

        ok, msg = await asyncio.to_thread(
            update_admin_pin_in_db, self.pin_current_input, self.pin_new_input
        )
        self.is_saving_pin = False
        if not ok:
            self.pin_modal_error = msg
            yield rx.toast.error(msg)
            return

        self.show_admin_pin_modal = False
        self.pin_current_input = ""
        self.pin_new_input = ""
        self.pin_confirm_input = ""
        yield rx.toast.success(msg)

    # -----------------------------------------------------------------------
    # CSV Report Exports (Inventory & Orders)
    # -----------------------------------------------------------------------

    def export_inventory_csv(self) -> rx.event.EventSpec:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["SKU", "Name", "Category", "Price", "Stock", "Stock Tag", "Status"])
        for i in self.items:
            if i["is_trashed"]:
                continue
            writer.writerow([
                i["sku"],
                i["name"],
                i["category"],
                f"{i['price']:.2f}",
                i["stock"],
                i["stock_tag"],
                i["status_label"],
            ])
        return rx.download(data=buf.getvalue(), filename="nexoria_inventory.csv")

    def export_orders_csv(self) -> rx.event.EventSpec:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "Order Number",
            "Customer",
            "Email",
            "Delivery Location",
            "Items",
            "Qty",
            "Total",
            "Payment",
            "Status",
            "Created At",
        ])
        for o in self.filtered_admin_orders:
            writer.writerow([
                o["order_number"],
                o["customer_name"],
                o["customer_email"],
                o["delivery_location"],
                o["items_summary"],
                o["total_items"],
                f"{o['total_amount']:.2f}",
                o["payment_method"],
                o["status"],
                o["created_at_fmt"],
            ])
        return rx.download(data=buf.getvalue(), filename="nexoria_orders.csv")

    async def delete_admin_order(self, order_id: int):
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        self.mutating_order_id = order_id
        self.mutating_order_action = "delete"
        self.mutating_order_target_status = ""
        yield

        ok, msg = await asyncio.to_thread(delete_order_in_db, order_id)
        if not ok:
            self.mutating_order_id = 0
            self.mutating_order_action = ""
            yield rx.toast.error(msg)
            return

        prev_items = list(self.items)
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        if self.show_order_detail_modal and self.selected_order["id"] == order_id:
            updated_sel = next((o for o in fresh_orders if o["id"] == order_id), None)
            if updated_sel:
                self.selected_order = updated_sel
        s_ids, t_ids, _, _, _ = self._diff_item_fields(prev_items, fresh_items)
        self.mutating_order_id = 0
        self.mutating_order_action = ""
        fade_nonce = self._apply_field_highlights(stock_ids=s_ids, tag_ids=t_ids)
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        if fade_nonce:
            yield [
                rx.toast.success(msg),
                InventoryState.fade_focused_highlights(fade_nonce),
            ]
        else:
            yield rx.toast.success(msg)

    # -----------------------------------------------------------------------
    # Trash Bin & Multi-Select Bulk Operations (Products & Orders)
    # -----------------------------------------------------------------------

    async def move_item_to_trash(self, item_id: int):
        """Soft-delete a single product into Trash."""
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((i for i in self.items if i["id"] == item_id), None)
        if not target:
            yield rx.toast.error("Item not found.")
            return

        self.mutating_item_id = item_id
        self.mutating_item_action = "trash"
        yield

        updated, msg = await asyncio.to_thread(
            trash_inventory_item, item_id, target["description"]
        )
        self.mutating_item_id = 0
        self.mutating_item_action = ""
        if updated is None and "Failed" in msg:
            yield rx.toast.error(msg)
            return

        final_item = updated or format_inventory_item(
            {**target, "is_active": False, "deleted_at": "trashed"}
        )
        self.items = [final_item if i["id"] == item_id else i for i in self.items]
        self.selected_item_ids = [x for x in self.selected_item_ids if x != item_id]
        self._clamp_pages()
        broadcast_live_update(items=self.items)
        yield rx.toast.info(f"Moved '{target['name']}' to Trash.")

    async def restore_trashed_item(self, item_id: int):
        """Restore a single product from Trash back to Active Inventory."""
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((i for i in self.items if i["id"] == item_id), None)
        if not target:
            yield rx.toast.error("Item not found.")
            return

        self.mutating_item_id = item_id
        self.mutating_item_action = "restore"
        yield

        updated, msg = await asyncio.to_thread(
            restore_trashed_inventory_item, item_id, target["description"]
        )
        self.mutating_item_id = 0
        self.mutating_item_action = ""
        if updated is None and "Failed" in msg:
            yield rx.toast.error(msg)
            return

        final_item = updated or format_inventory_item(
            {**target, "is_active": True, "deleted_at": None}
        )
        self.items = [final_item if i["id"] == item_id else i for i in self.items]
        self.selected_item_ids = [x for x in self.selected_item_ids if x != item_id]
        self._clamp_pages()
        fade_nonce = self._apply_field_highlights(status_ids=[item_id])
        broadcast_live_update(items=self.items)
        yield [
            rx.toast.success(f"Restored '{target['name']}' to Inventory."),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    async def move_order_to_trash(self, order_id: int):
        """Soft-delete a single order into Trash."""
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((o for o in self.all_orders if o["id"] == order_id), None)
        if not target:
            yield rx.toast.error("Order not found.")
            return

        self.mutating_order_id = order_id
        self.mutating_order_action = "trash"
        yield

        ok, msg = await asyncio.to_thread(trash_order_in_db, order_id, target["notes"])
        self.mutating_order_id = 0
        self.mutating_order_action = ""
        if not ok:
            yield rx.toast.error(msg)
            return

        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        self.selected_order_ids = [x for x in self.selected_order_ids if x != order_id]
        if self.show_order_detail_modal and self.selected_order["id"] == order_id:
            self.show_order_detail_modal = False
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.info(f"Moved {target['order_number']} to Trash.")

    async def restore_trashed_order(self, order_id: int):
        """Restore a single order from Trash back to Orders."""
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        target = next((o for o in self.all_orders if o["id"] == order_id), None)
        if not target:
            yield rx.toast.error("Order not found.")
            return

        self.mutating_order_id = order_id
        self.mutating_order_action = "restore"
        yield

        ok, msg = await asyncio.to_thread(
            restore_trashed_order_in_db, order_id, target["notes"]
        )
        self.mutating_order_id = 0
        self.mutating_order_action = ""
        if not ok:
            yield rx.toast.error(msg)
            return

        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        self.selected_order_ids = [x for x in self.selected_order_ids if x != order_id]
        fade_nonce = self._apply_field_highlights(order_status_ids=[order_id])
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield [
            rx.toast.success(f"Restored {target['order_number']} from Trash."),
            InventoryState.fade_focused_highlights(fade_nonce),
        ]

    def open_empty_trash_modal(self) -> None:
        self.show_empty_trash_modal = True

    def set_show_empty_trash_modal(self, val: bool) -> None:
        self.show_empty_trash_modal = val

    async def execute_empty_trash(self):
        """Permanently delete all trashed products and orders."""
        if not await self._require_admin():
            yield rx.toast.error("Admin role required.")
            return

        item_ids = [i["id"] for i in self.trashed_items]
        order_ids = [o["id"] for o in self.trashed_orders]
        if not item_ids and not order_ids:
            self.show_empty_trash_modal = False
            yield rx.toast.info("Trash is already empty.")
            return

        self.is_emptying_trash = True
        yield

        for iid in item_ids:
            await asyncio.to_thread(delete_inventory_item, iid)
        for oid in order_ids:
            await asyncio.to_thread(delete_order_in_db, oid)

        self.is_emptying_trash = False
        self.show_empty_trash_modal = False
        self.selected_item_ids = []
        self.selected_order_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.success(
            f"Emptied Trash ({len(item_ids)} product(s), {len(order_ids)} order(s) deleted)."
        )

    async def bulk_archive_selected_items(self):
        if not await self._require_admin() or not self.selected_item_ids:
            return
        ids = list(self.selected_item_ids)
        self.is_bulk_acting = True
        yield
        for iid in ids:
            await asyncio.to_thread(update_inventory_item, iid, {"is_active": False})
        self.is_bulk_acting = False
        self.selected_item_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.info(f"Archived {len(ids)} product(s).")

    async def bulk_restore_selected_archived_items(self):
        if not await self._require_admin() or not self.selected_item_ids:
            return
        ids = list(self.selected_item_ids)
        self.is_bulk_acting = True
        yield
        for iid in ids:
            await asyncio.to_thread(update_inventory_item, iid, {"is_active": True})
        self.is_bulk_acting = False
        self.selected_item_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.success(f"Restored {len(ids)} product(s) to Inventory.")

    async def bulk_trash_selected_items(self):
        if not await self._require_admin() or not self.selected_item_ids:
            return
        ids = list(self.selected_item_ids)
        by_id = {i["id"]: i for i in self.items}
        self.is_bulk_acting = True
        yield
        for iid in ids:
            desc = by_id[iid]["description"] if iid in by_id else ""
            await asyncio.to_thread(trash_inventory_item, iid, desc)
        self.is_bulk_acting = False
        self.selected_item_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.info(f"Moved {len(ids)} product(s) to Trash.")

    async def bulk_restore_selected_trashed_items(self):
        if not await self._require_admin() or not self.selected_item_ids:
            return
        ids = list(self.selected_item_ids)
        by_id = {i["id"]: i for i in self.items}
        self.is_bulk_acting = True
        yield
        for iid in ids:
            desc = by_id[iid]["description"] if iid in by_id else ""
            await asyncio.to_thread(restore_trashed_inventory_item, iid, desc)
        self.is_bulk_acting = False
        self.selected_item_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.success(f"Restored {len(ids)} product(s) from Trash.")

    async def bulk_delete_selected_trashed_items(self):
        if not await self._require_admin() or not self.selected_item_ids:
            return
        ids = list(self.selected_item_ids)
        self.is_bulk_acting = True
        yield
        for iid in ids:
            await asyncio.to_thread(delete_inventory_item, iid)
        self.is_bulk_acting = False
        self.selected_item_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.success(f"Permanently deleted {len(ids)} product(s).")

    async def bulk_trash_selected_orders(self):
        if not await self._require_admin() or not self.selected_order_ids:
            return
        ids = list(self.selected_order_ids)
        by_id = {o["id"]: o for o in self.all_orders}
        self.is_bulk_acting = True
        yield
        for oid in ids:
            notes = by_id[oid]["notes"] if oid in by_id else ""
            await asyncio.to_thread(trash_order_in_db, oid, notes)
        self.is_bulk_acting = False
        self.selected_order_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.info(f"Moved {len(ids)} order(s) to Trash.")

    async def bulk_restore_selected_trashed_orders(self):
        if not await self._require_admin() or not self.selected_order_ids:
            return
        ids = list(self.selected_order_ids)
        by_id = {o["id"]: o for o in self.all_orders}
        self.is_bulk_acting = True
        yield
        for oid in ids:
            notes = by_id[oid]["notes"] if oid in by_id else ""
            await asyncio.to_thread(restore_trashed_order_in_db, oid, notes)
        self.is_bulk_acting = False
        self.selected_order_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.success(f"Restored {len(ids)} order(s) from Trash.")

    async def bulk_delete_selected_trashed_orders(self):
        if not await self._require_admin() or not self.selected_order_ids:
            return
        ids = list(self.selected_order_ids)
        self.is_bulk_acting = True
        yield
        for oid in ids:
            await asyncio.to_thread(delete_order_in_db, oid)
        self.is_bulk_acting = False
        self.selected_order_ids = []
        fresh_items, fresh_orders = await self.async_refresh_from_postgrest()
        broadcast_live_update(items=fresh_items, orders=fresh_orders)
        yield rx.toast.success(f"Permanently deleted {len(ids)} order(s).")
