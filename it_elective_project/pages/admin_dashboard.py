"""Nexoria Admin Inventory CRUD & Order Management with Fixed Left Side Panel, Images & Pagination."""

import reflex as rx

from it_elective_project.components.badges import (
    category_badge,
    item_active_badge,
    order_status_badge,
    stock_status_badge,
)
from it_elective_project.components.guards import admin_route_guard
from it_elective_project.components.inventory_modals import (
    delete_confirmation_modal,
    inventory_item_modal,
)
from it_elective_project.components.navbar import (
    mobile_nav_drawer,
    mobile_top_navbar,
    nexoria_sidebar,
    pagination_bar,
)
from it_elective_project.models import InventoryItem, OrderRecord
from it_elective_project.state.inventory_state import CATEGORIES, InventoryState

STOCK_FILTERS: list[str] = [
    "All",
    "Optimal Stock",
    "Low Stock",
    "Over-Stock",
    "Out of Stock",
]

ORDER_STATUS_FILTERS: list[str] = [
    "All",
    "Pending",
    "Processing",
    "Completed",
    "Cancelled",
]


def _kpi_tile(
    label: str,
    value: rx.Var | str,
    sub: rx.Var | str,
    icon_name: str,
    accent: str,
) -> rx.Component:
    return rx.box(
        rx.hstack(
            rx.vstack(
                rx.text(label, size="1", color="#94A3B8", weight="medium"),
                rx.heading(value, size="5", weight="bold", color="white"),
                rx.text(sub, size="1", color="#64748B"),
                spacing="1",
                align="start",
            ),
            rx.spacer(),
            rx.box(
                rx.icon(icon_name, size=22, color=accent),
                padding="10px",
                border_radius="12px",
                background="rgba(148, 163, 184, 0.08)",
            ),
            width="100%",
            align="center",
        ),
        padding="16px",
        border_radius="14px",
        background="#151D2E",
        border="1px solid #24314A",
    )


def _stock_filter_pill(label: str) -> rx.Component:
    is_selected = InventoryState.selected_stock_filter == label
    return rx.button(
        label,
        size="1",
        radius="full",
        variant=rx.cond(is_selected, "solid", "soft"),
        color_scheme=rx.match(
            label,
            ("Out of Stock", "red"),
            ("Low Stock", "amber"),
            ("Over-Stock", "purple"),
            ("Optimal Stock", "teal"),
            "indigo",
        ),
        on_click=InventoryState.set_selected_stock_filter(label),
        cursor="pointer",
    )


def _render_inventory_row(item: InventoryItem) -> rx.Component:
    return rx.table.row(
        rx.table.cell(
            rx.hstack(
                rx.image(
                    src=item["image_url"],
                    width="44px",
                    height="44px",
                    border_radius="10px",
                    object_fit="cover",
                ),
                rx.vstack(
                    rx.text(item["name"], weight="bold", size="2", color="white"),
                    rx.text(item["sku"], size="1", color="#34D399"),
                    spacing="0",
                ),
                spacing="3",
                align="center",
            )
        ),
        rx.table.cell(category_badge(item["category"])),
        rx.table.cell(
            rx.text(item["price_fmt"], weight="bold", size="2", color="#FBBF24"),
        ),
        rx.table.cell(
            rx.vstack(
                rx.hstack(
                    rx.icon_button(
                        rx.icon("minus", size=12),
                        size="1",
                        variant="soft",
                        color_scheme="gray",
                        on_click=InventoryState.quick_adjust_stock(item["id"], -1),
                        disabled=item["stock"] <= 0,
                        cursor="pointer",
                    ),
                    rx.box(
                        rx.text(item["stock"], weight="bold", size="2", text_align="center", color="white"),
                        min_width="32px",
                    ),
                    rx.icon_button(
                        rx.icon("plus", size=12),
                        size="1",
                        variant="soft",
                        color_scheme="indigo",
                        on_click=InventoryState.quick_adjust_stock(item["id"], 1),
                        cursor="pointer",
                    ),
                    rx.button(
                        "+10",
                        size="1",
                        variant="outline",
                        color_scheme="jade",
                        on_click=InventoryState.quick_adjust_stock(item["id"], 10),
                        cursor="pointer",
                    ),
                    spacing="1",
                    align="center",
                ),
                rx.text(
                    f"Low ≤ {item['low_stock_threshold']} • Over ≥ {item['over_stock_threshold']}",
                    size="1",
                    color="#64748B",
                ),
                spacing="1",
                align="start",
            )
        ),
        rx.table.cell(stock_status_badge(item)),
        rx.table.cell(
            rx.button(
                item_active_badge(item),
                variant="ghost",
                size="1",
                on_click=InventoryState.toggle_item_active_status(item["id"]),
                cursor="pointer",
            )
        ),
        rx.table.cell(
            rx.hstack(
                rx.button(
                    rx.icon("pencil", size=13),
                    "Edit",
                    size="1",
                    variant="soft",
                    color_scheme="gray",
                    on_click=InventoryState.open_edit_modal(item),
                    cursor="pointer",
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=13),
                    size="1",
                    variant="soft",
                    color_scheme="red",
                    on_click=InventoryState.confirm_delete_item(item),
                    cursor="pointer",
                ),
                spacing="2",
            )
        ),
        align="center",
    )


def _inventory_management_section() -> rx.Component:
    return rx.vstack(
        # Filter & Action Bar
        rx.box(
            rx.vstack(
                rx.flex(
                    rx.input(
                        rx.input.slot(rx.icon("search", size=16, color="#818CF8")),
                        placeholder="Search products...",
                        value=InventoryState.search_query,
                        on_change=InventoryState.set_search_query,
                        width="100%",
                        max_width=rx.breakpoints(initial="100%", md="360px"),
                    ),
                    rx.hstack(
                        rx.select(
                            CATEGORIES,
                            value=InventoryState.selected_category,
                            on_change=InventoryState.set_selected_category,
                        ),
                        rx.spacer(),
                        rx.button(
                            rx.icon("plus", size=16),
                            "Add Product",
                            style={
                                "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                "color": "white",
                                "fontWeight": "bold",
                                "cursor": "pointer",
                            },
                            on_click=InventoryState.open_create_modal,
                        ),
                        width=rx.breakpoints(initial="100%", md="auto"),
                        flex=rx.breakpoints(initial="none", md="1"),
                        align="center",
                        spacing="3",
                    ),
                    direction=rx.breakpoints(initial="column", md="row"),
                    align=rx.breakpoints(initial="stretch", md="center"),
                    gap="3",
                    width="100%",
                ),
                rx.hstack(
                    rx.foreach(STOCK_FILTERS, _stock_filter_pill),
                    spacing="2",
                    wrap="wrap",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            padding="16px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        # Paginated Table (Horizontally Scrollable on Mobile/Tablet)
        rx.box(
            rx.cond(
                InventoryState.paginated_filtered_items.length() > 0,
                rx.vstack(
                    rx.box(
                        rx.table.root(
                            rx.table.header(
                                rx.table.row(
                                    rx.table.column_header_cell("Product"),
                                    rx.table.column_header_cell("Category"),
                                    rx.table.column_header_cell("Price"),
                                    rx.table.column_header_cell("Stock"),
                                    rx.table.column_header_cell("Stock Tag"),
                                    rx.table.column_header_cell("Status"),
                                    rx.table.column_header_cell("Actions"),
                                )
                            ),
                            rx.table.body(
                                rx.foreach(
                                    InventoryState.paginated_filtered_items,
                                    _render_inventory_row,
                                )
                            ),
                            width="100%",
                            min_width="780px",
                        ),
                        width="100%",
                        overflow_x="auto",
                    ),
                    pagination_bar(
                        InventoryState.inv_page,
                        InventoryState.inv_total_pages,
                        InventoryState.prev_inv_page,
                        InventoryState.next_inv_page,
                    ),
                    spacing="2",
                    width="100%",
                ),
                rx.center(
                    rx.vstack(
                        rx.icon("package-search", size=36, color="#334155"),
                        rx.text("No matching products", color="#94A3B8"),
                        spacing="2",
                        align="center",
                        padding="36px",
                    ),
                    width="100%",
                ),
            ),
            padding="12px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        spacing="4",
        width="100%",
    )


def _order_status_filter_pill(status_label: str) -> rx.Component:
    selected = InventoryState.order_status_filter == status_label
    return rx.button(
        status_label,
        size="1",
        radius="full",
        variant=rx.cond(selected, "solid", "soft"),
        color_scheme="indigo",
        on_click=InventoryState.set_order_status_filter(status_label),
        cursor="pointer",
    )


def _render_admin_order_row(order: OrderRecord) -> rx.Component:
    return rx.table.row(
        rx.table.cell(
            rx.vstack(
                rx.text(order["order_number"], weight="bold", size="2", color="#34D399"),
                rx.text(order["created_at_fmt"], size="1", color="#64748B"),
                spacing="0",
            )
        ),
        rx.table.cell(
            rx.vstack(
                rx.text(order["customer_name"], weight="bold", size="2", color="white"),
                rx.text(order["customer_email"], size="1", color="#94A3B8"),
                rx.hstack(
                    rx.icon("map-pin", size=12, color="#34D399"),
                    rx.text(order["delivery_location"], size="1", color="#34D399"),
                    spacing="1",
                    align="center",
                ),
                spacing="0",
            )
        ),
        rx.table.cell(
            rx.vstack(
                rx.text(order["items_summary"], size="2", color="#E2E8F0", max_width="320px"),
                rx.badge(
                    order["payment_method"],
                    color_scheme="teal",
                    variant="soft",
                    size="1",
                ),
                spacing="1",
                align="start",
            )
        ),
        rx.table.cell(
            rx.text(order["total_amount_fmt"], weight="bold", size="2", color="#FBBF24"),
        ),
        rx.table.cell(order_status_badge(order)),
        rx.table.cell(
            rx.hstack(
                rx.button(
                    "Pending",
                    size="1",
                    variant="soft",
                    color_scheme="amber",
                    disabled=order["status"] == "Pending",
                    on_click=InventoryState.change_order_status(order["id"], "Pending"),
                    cursor="pointer",
                ),
                rx.button(
                    "Processing",
                    size="1",
                    variant="soft",
                    color_scheme="blue",
                    disabled=order["status"] == "Processing",
                    on_click=InventoryState.change_order_status(order["id"], "Processing"),
                    cursor="pointer",
                ),
                rx.button(
                    "Complete",
                    size="1",
                    variant="soft",
                    color_scheme="green",
                    disabled=order["status"] == "Completed",
                    on_click=InventoryState.change_order_status(order["id"], "Completed"),
                    cursor="pointer",
                ),
                rx.button(
                    "Cancel",
                    size="1",
                    variant="soft",
                    color_scheme="red",
                    disabled=order["status"] == "Cancelled",
                    on_click=InventoryState.change_order_status(order["id"], "Cancelled"),
                    cursor="pointer",
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=13),
                    size="1",
                    variant="soft",
                    color_scheme="red",
                    on_click=InventoryState.delete_admin_order(order["id"]),
                    cursor="pointer",
                ),
                spacing="1",
                align="center",
            )
        ),
        align="center",
    )


def _orders_management_section() -> rx.Component:
    return rx.vstack(
        rx.box(
            rx.hstack(
                rx.foreach(ORDER_STATUS_FILTERS, _order_status_filter_pill),
                spacing="2",
                wrap="wrap",
                width="100%",
            ),
            padding="14px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        rx.box(
            rx.cond(
                InventoryState.paginated_admin_orders.length() > 0,
                rx.vstack(
                    rx.box(
                        rx.table.root(
                            rx.table.header(
                                rx.table.row(
                                    rx.table.column_header_cell("Order"),
                                    rx.table.column_header_cell("Customer"),
                                    rx.table.column_header_cell("Items"),
                                    rx.table.column_header_cell("Total"),
                                    rx.table.column_header_cell("Status"),
                                    rx.table.column_header_cell("Actions"),
                                )
                            ),
                            rx.table.body(
                                rx.foreach(
                                    InventoryState.paginated_admin_orders,
                                    _render_admin_order_row,
                                )
                            ),
                            width="100%",
                            min_width="820px",
                        ),
                        width="100%",
                        overflow_x="auto",
                    ),
                    pagination_bar(
                        InventoryState.admin_order_page,
                        InventoryState.admin_order_total_pages,
                        InventoryState.prev_admin_order_page,
                        InventoryState.next_admin_order_page,
                    ),
                    spacing="2",
                    width="100%",
                ),
                rx.center(
                    rx.text("No orders found", color="#94A3B8", padding="36px"),
                    width="100%",
                ),
            ),
            padding="12px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        spacing="4",
        width="100%",
    )


def _admin_dashboard_shell() -> rx.Component:
    """Responsive Admin shell: Mobile Top Bar + Drawer (<1024px) & Fixed Left Sidebar (1024px+)."""
    return rx.flex(
        mobile_top_navbar("admin"),
        mobile_nav_drawer("admin"),
        nexoria_sidebar("admin"),
        inventory_item_modal(),
        delete_confirmation_modal(),
        rx.box(
            rx.vstack(
                rx.cond(
                    InventoryState.is_loading | InventoryState.is_mutating,
                    rx.box(
                        rx.hstack(
                            rx.spinner(size="2", color="#34D399"),
                            rx.text(
                                "Processing request & syncing with Supabase...",
                                size="2",
                                weight="bold",
                                color="#34D399",
                            ),
                            spacing="2",
                            align="center",
                        ),
                        padding="10px 16px",
                        border_radius="12px",
                        background="rgba(52, 211, 153, 0.12)",
                        border="1px solid rgba(52, 211, 153, 0.35)",
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.grid(
                    _kpi_tile(
                        "Products",
                        f"{InventoryState.total_sku_count} SKUs",
                        f"{InventoryState.total_units_in_stock} total units",
                        "boxes",
                        "#818CF8",
                    ),
                    _kpi_tile(
                        "Stock Value",
                        InventoryState.total_inventory_value_fmt,
                        "Active warehouse value",
                        "philippine-peso",
                        "#FBBF24",
                    ),
                    _kpi_tile(
                        "Stock Alerts",
                        f"{InventoryState.low_stock_count} Low / Out",
                        f"{InventoryState.over_stock_count} Over-Stock",
                        "triangle-alert",
                        "#F59E0B",
                    ),
                    _kpi_tile(
                        "Revenue",
                        InventoryState.total_revenue_fmt,
                        f"{InventoryState.total_orders_count} orders ({InventoryState.pending_orders_count} pending)",
                        "trending-up",
                        "#34D399",
                    ),
                    columns=rx.breakpoints(initial="1", sm="2", lg="4"),
                    spacing="3",
                    width="100%",
                ),
                rx.cond(
                    InventoryState.admin_active_tab == "inventory",
                    _inventory_management_section(),
                    _orders_management_section(),
                ),
                spacing="4",
                width="100%",
            ),
            flex="1",
            min_width="0",
            min_height="0",
            width="100%",
            overflow_y="auto",
            padding=rx.breakpoints(initial="14px", sm="20px", md="24px"),
            background="#0B0F1A",
        ),
        direction=rx.breakpoints(initial="column", lg="row"),
        width="100%",
        max_width="100vw",
        height="100dvh",
        overflow="hidden",
        background="#0B0F1A",
    )


def admin_dashboard_page() -> rx.Component:
    return admin_route_guard(_admin_dashboard_shell())
