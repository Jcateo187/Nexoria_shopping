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
    admin_order_detail_modal,
    admin_pin_settings_modal,
    delete_confirmation_modal,
    delete_order_confirmation_modal,
    empty_trash_confirmation_modal,
    inventory_item_modal,
)
from it_elective_project.components.navbar import (
    mobile_nav_drawer,
    mobile_top_navbar,
    nexoria_sidebar,
    pagination_bar,
)
from it_elective_project.components.skeletons import (
    active_carts_table_skeleton,
    admin_orders_table_skeleton,
    analytics_charts_skeleton,
    inventory_table_skeleton,
    kpi_grid_skeleton,
)
from it_elective_project.models import ActiveCartSummary, InventoryItem, OrderRecord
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

INV_SORT_OPTIONS: list[str] = [
    "Newest",
    "Oldest",
    "Stock: Low to High",
    "Price: High to Low",
]

ORDER_SORT_OPTIONS: list[str] = [
    "Newest",
    "Oldest",
    "Highest Total",
    "Lowest Total",
]


def _top_trash_icon_button() -> rx.Component:
    """Top-bar Trash icon button with live trashed-item count badge."""
    is_trash_tab = InventoryState.admin_active_tab == "trash"
    return rx.box(
        rx.icon_button(
            rx.icon("trash-2", size=17),
            size="2",
            variant=rx.cond(is_trash_tab, "solid", "soft"),
            color_scheme=rx.cond(is_trash_tab, "red", "gray"),
            title="Trash",
            on_click=InventoryState.open_trash_view,
            cursor="pointer",
        ),
        rx.cond(
            InventoryState.total_trash_count > 0,
            rx.box(
                rx.text(
                    InventoryState.total_trash_count,
                    font_size="10px",
                    weight="bold",
                    color="white",
                    line_height="1",
                ),
                position="absolute",
                top="-5px",
                right="-5px",
                padding_x="5px",
                padding_y="2px",
                border_radius="999px",
                background="#EF4444",
                border="1px solid #0B0F1A",
                pointer_events="none",
            ),
            rx.fragment(),
        ),
        position="relative",
        flex_shrink="0",
    )


def _select_mode_toggle_button() -> rx.Component:
    """Icon-only Select toggle button for multi-select bulk actions."""
    return rx.icon_button(
        rx.icon("list-checks", size=16),
        size="2",
        variant=rx.cond(InventoryState.select_mode, "solid", "soft"),
        color_scheme="indigo",
        title="Select",
        on_click=InventoryState.toggle_select_mode,
        cursor="pointer",
    )


def _select_all_header_cell() -> rx.Component:
    return rx.cond(
        InventoryState.select_mode,
        rx.table.column_header_cell(
            rx.icon_button(
                rx.cond(
                    InventoryState.is_all_current_page_selected,
                    rx.icon("square-check", size=15),
                    rx.icon("square", size=15),
                ),
                size="1",
                variant="ghost",
                color_scheme=rx.cond(
                    InventoryState.is_all_current_page_selected, "indigo", "gray"
                ),
                title="Select all on page",
                on_click=InventoryState.toggle_select_all_current_page,
                cursor="pointer",
            ),
            width="42px",
        ),
        rx.fragment(),
    )


def _item_select_cell(item_id: rx.Var[int]) -> rx.Component:
    is_checked = InventoryState.selected_item_ids.contains(item_id)
    return rx.cond(
        InventoryState.select_mode,
        rx.table.cell(
            rx.icon_button(
                rx.cond(
                    is_checked,
                    rx.icon("square-check", size=15),
                    rx.icon("square", size=15),
                ),
                size="1",
                variant="ghost",
                color_scheme=rx.cond(is_checked, "indigo", "gray"),
                title="Select",
                on_click=InventoryState.toggle_select_item(item_id),
                cursor="pointer",
            ),
            width="42px",
        ),
        rx.fragment(),
    )


def _order_select_cell(order_id: rx.Var[int]) -> rx.Component:
    is_checked = InventoryState.selected_order_ids.contains(order_id)
    return rx.cond(
        InventoryState.select_mode,
        rx.table.cell(
            rx.icon_button(
                rx.cond(
                    is_checked,
                    rx.icon("square-check", size=15),
                    rx.icon("square", size=15),
                ),
                size="1",
                variant="ghost",
                color_scheme=rx.cond(is_checked, "indigo", "gray"),
                title="Select",
                on_click=InventoryState.toggle_select_order(order_id),
                cursor="pointer",
            ),
            width="42px",
        ),
        rx.fragment(),
    )


def _clearable_search_input(
    placeholder: str,
    value: rx.Var[str],
    on_change,
    on_clear,
    icon_color: str = "#818CF8",
    max_w: str = "340px",
) -> rx.Component:
    return rx.box(
        rx.debounce_input(
            rx.input(
                rx.input.slot(rx.icon("search", size=16, color=icon_color)),
                rx.input.slot(
                    rx.cond(
                        value != "",
                        rx.icon_button(
                            rx.icon("x", size=13),
                            size="1",
                            variant="ghost",
                            color_scheme="gray",
                            title="Clear search",
                            on_click=on_clear,
                            cursor="pointer",
                        ),
                        rx.fragment(),
                    ),
                    side="right",
                ),
                placeholder=placeholder,
                value=value,
                on_change=on_change,
                width="100%",
            ),
            debounce_timeout=250,
            force_notify_by_enter=True,
            force_notify_on_blur=True,
        ),
        width="100%",
        max_width=rx.breakpoints(initial="100%", md=max_w),
    )


def _bulk_action_bar(mode: str) -> rx.Component:
    """Compact contextual action bar shown when one or more rows are selected."""
    if mode == "inventory":
        action_controls = rx.hstack(
            rx.button(
                rx.icon("archive", size=13),
                "Archive",
                size="1",
                variant="soft",
                color_scheme="amber",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_archive_selected_items,
                cursor="pointer",
            ),
            rx.icon_button(
                rx.icon("trash-2", size=14),
                size="1",
                variant="soft",
                color_scheme="red",
                title="Move Selected to Trash",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_trash_selected_items,
                cursor="pointer",
            ),
            spacing="2",
            align="center",
        )
    elif mode == "archive":
        action_controls = rx.hstack(
            rx.button(
                rx.icon("archive-restore", size=13),
                "Restore",
                size="1",
                variant="soft",
                color_scheme="jade",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_restore_selected_archived_items,
                cursor="pointer",
            ),
            rx.icon_button(
                rx.icon("trash-2", size=14),
                size="1",
                variant="soft",
                color_scheme="red",
                title="Move Selected to Trash",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_trash_selected_items,
                cursor="pointer",
            ),
            spacing="2",
            align="center",
        )
    elif mode == "orders":
        action_controls = rx.icon_button(
            rx.icon("trash-2", size=14),
            size="1",
            variant="soft",
            color_scheme="red",
            title="Move Selected to Trash",
            loading=InventoryState.is_bulk_acting,
            on_click=InventoryState.bulk_trash_selected_orders,
            cursor="pointer",
        )
    elif mode == "trash_products":
        action_controls = rx.hstack(
            rx.button(
                rx.icon("rotate-ccw", size=13),
                "Restore",
                size="1",
                variant="soft",
                color_scheme="jade",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_restore_selected_trashed_items,
                cursor="pointer",
            ),
            rx.icon_button(
                rx.icon("trash-2", size=14),
                size="1",
                variant="solid",
                color_scheme="red",
                title="Delete Selected Permanently",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_delete_selected_trashed_items,
                cursor="pointer",
            ),
            spacing="2",
            align="center",
        )
    else:
        action_controls = rx.hstack(
            rx.button(
                rx.icon("rotate-ccw", size=13),
                "Restore",
                size="1",
                variant="soft",
                color_scheme="jade",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_restore_selected_trashed_orders,
                cursor="pointer",
            ),
            rx.icon_button(
                rx.icon("trash-2", size=14),
                size="1",
                variant="solid",
                color_scheme="red",
                title="Delete Selected Permanently",
                loading=InventoryState.is_bulk_acting,
                on_click=InventoryState.bulk_delete_selected_trashed_orders,
                cursor="pointer",
            ),
            spacing="2",
            align="center",
        )

    return rx.cond(
        InventoryState.selected_count > 0,
        rx.box(
            rx.hstack(
                rx.badge(
                    f"{InventoryState.selected_count} selected",
                    color_scheme="indigo",
                    variant="solid",
                    radius="full",
                    size="2",
                ),
                action_controls,
                rx.spacer(),
                rx.icon_button(
                    rx.icon("x", size=14),
                    size="1",
                    variant="ghost",
                    color_scheme="gray",
                    title="Clear selection",
                    on_click=InventoryState.clear_selections,
                    cursor="pointer",
                ),
                align="center",
                spacing="3",
                width="100%",
                wrap="wrap",
            ),
            padding="10px 14px",
            border_radius="12px",
            background="rgba(99, 102, 241, 0.14)",
            border="1px solid rgba(129, 140, 248, 0.40)",
            width="100%",
        ),
        rx.fragment(),
    )


def _kpi_tile(
    label: str,
    value: rx.Var | str,
    sub: rx.Var | str,
    icon_name: str,
    accent: str,
    on_click_handler=None,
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
        cursor="pointer" if on_click_handler is not None else "default",
        _hover={"border_color": "#4F46E5"} if on_click_handler is not None else {},
        transition="border-color 0.16s ease",
        on_click=on_click_handler,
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
    is_busy = InventoryState.mutating_item_id == item["id"]
    is_stock_busy = is_busy & (InventoryState.mutating_item_action == "stock")
    is_edit_busy = is_busy & (InventoryState.mutating_item_action == "edit")
    is_archive_busy = is_busy & (InventoryState.mutating_item_action == "archive")
    is_trash_busy = is_busy & (
        (InventoryState.mutating_item_action == "trash")
        | (InventoryState.mutating_item_action == "delete")
    )
    is_tag_busy = (is_stock_busy & InventoryState.mutating_stock_tag_will_change) | is_edit_busy

    stock_changed = InventoryState.stock_changed_ids.contains(item["id"])
    tag_changed = InventoryState.stock_tag_changed_ids.contains(item["id"])
    price_changed = InventoryState.price_changed_ids.contains(item["id"])
    info_changed = InventoryState.info_changed_ids.contains(item["id"])
    status_changed = InventoryState.status_changed_ids.contains(item["id"])

    return rx.table.row(
        _item_select_cell(item["id"]),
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
                    rx.text(
                        item["name"],
                        weight="bold",
                        size="2",
                        color=rx.cond(info_changed, "#34D399", "white"),
                        transition="color 0.2s ease",
                    ),
                    rx.text(item["sku"], size="1", color="#34D399"),
                    spacing="0",
                ),
                spacing="3",
                align="center",
            )
        ),
        rx.table.cell(category_badge(item["category"])),
        rx.table.cell(
            rx.skeleton(
                rx.box(
                    rx.text(item["price_fmt"], weight="bold", size="2", color="#FBBF24"),
                    padding_x=rx.cond(price_changed, "6px", "0px"),
                    padding_y=rx.cond(price_changed, "2px", "0px"),
                    border_radius="6px",
                    background=rx.cond(price_changed, "rgba(251, 191, 36, 0.18)", "transparent"),
                    border=rx.cond(price_changed, "1px solid rgba(251, 191, 36, 0.65)", "1px solid transparent"),
                    display="inline-block",
                    transition="all 0.2s ease",
                ),
                loading=is_edit_busy,
            ),
        ),
        rx.table.cell(
            rx.vstack(
                rx.hstack(
                    rx.icon_button(
                        rx.icon("minus", size=12),
                        size="1",
                        variant="soft",
                        color_scheme="gray",
                        title="Decrease stock",
                        on_click=InventoryState.quick_adjust_stock(item["id"], -1),
                        disabled=is_stock_busy | (item["stock"] <= 0),
                        cursor="pointer",
                    ),
                    rx.skeleton(
                        rx.box(
                            rx.text(
                                item["stock"],
                                weight="bold",
                                size="2",
                                text_align="center",
                                color=rx.cond(stock_changed, "#34D399", "white"),
                            ),
                            min_width="34px",
                            padding_x="4px",
                            padding_y="1px",
                            border_radius="6px",
                            background=rx.cond(
                                stock_changed, "rgba(52, 211, 153, 0.18)", "transparent"
                            ),
                            border=rx.cond(
                                stock_changed,
                                "1px solid rgba(52, 211, 153, 0.70)",
                                "1px solid transparent",
                            ),
                            transition="all 0.2s ease",
                        ),
                        loading=is_stock_busy,
                    ),
                    rx.icon_button(
                        rx.icon("plus", size=12),
                        size="1",
                        variant="soft",
                        color_scheme="indigo",
                        title="Increase stock",
                        on_click=InventoryState.quick_adjust_stock(item["id"], 1),
                        disabled=is_stock_busy,
                        cursor="pointer",
                    ),
                    rx.button(
                        "+10",
                        size="1",
                        variant="outline",
                        color_scheme="jade",
                        on_click=InventoryState.quick_adjust_stock(item["id"], 10),
                        disabled=is_stock_busy,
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
        rx.table.cell(
            rx.skeleton(
                rx.box(
                    stock_status_badge(item),
                    display="inline-flex",
                    border_radius="999px",
                    box_shadow=rx.cond(
                        tag_changed, "0 0 0 2px rgba(52, 211, 153, 0.65)", "none"
                    ),
                    transition="box-shadow 0.2s ease",
                ),
                loading=is_tag_busy,
            )
        ),
        rx.table.cell(
            rx.skeleton(
                rx.box(
                    item_active_badge(item),
                    display="inline-flex",
                    border_radius="999px",
                    box_shadow=rx.cond(
                        status_changed, "0 0 0 2px rgba(52, 211, 153, 0.65)", "none"
                    ),
                    transition="box-shadow 0.2s ease",
                ),
                loading=is_archive_busy,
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
                    loading=is_edit_busy,
                    on_click=InventoryState.open_edit_modal(item),
                    cursor="pointer",
                ),
                rx.button(
                    rx.icon("archive", size=13),
                    "Archive",
                    size="1",
                    variant="soft",
                    color_scheme="amber",
                    loading=is_archive_busy,
                    disabled=is_archive_busy,
                    on_click=InventoryState.archive_item(item["id"]),
                    cursor="pointer",
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=13),
                    size="1",
                    variant="soft",
                    color_scheme="red",
                    title="Move to Trash",
                    loading=is_trash_busy,
                    disabled=is_trash_busy,
                    on_click=InventoryState.move_item_to_trash(item["id"]),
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
                    _clearable_search_input(
                        "Search products...",
                        InventoryState.search_query,
                        InventoryState.set_search_query,
                        InventoryState.clear_search_query,
                        max_w="320px",
                    ),
                    rx.hstack(
                        rx.select(
                            CATEGORIES,
                            value=InventoryState.selected_category,
                            on_change=InventoryState.set_selected_category,
                        ),
                        rx.select(
                            INV_SORT_OPTIONS,
                            value=InventoryState.inv_sort_by,
                            on_change=InventoryState.set_inv_sort_by,
                        ),
                        rx.spacer(),
                        _select_mode_toggle_button(),
                        rx.button(
                            rx.icon("download", size=14),
                            "CSV",
                            size="2",
                            variant="soft",
                            color_scheme="gray",
                            on_click=InventoryState.export_inventory_csv,
                            cursor="pointer",
                        ),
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
                        spacing="2",
                        wrap="wrap",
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
        _bulk_action_bar("inventory"),
        # Paginated Table (Skeleton on initial empty load; live rows with per-row focus thereafter)
        rx.box(
            rx.cond(
                InventoryState.show_initial_skeleton,
                inventory_table_skeleton(6),
                rx.cond(
                    InventoryState.paginated_filtered_items.length() > 0,
                    rx.vstack(
                        rx.box(
                            rx.table.root(
                                rx.table.header(
                                    rx.table.row(
                                        _select_all_header_cell(),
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


def _render_archived_row(item: InventoryItem) -> rx.Component:
    is_busy = InventoryState.mutating_item_id == item["id"]
    is_restore_busy = is_busy & (InventoryState.mutating_item_action == "restore")
    is_edit_busy = is_busy & (InventoryState.mutating_item_action == "edit")
    is_trash_busy = is_busy & (
        (InventoryState.mutating_item_action == "trash")
        | (InventoryState.mutating_item_action == "delete")
    )
    status_changed = InventoryState.status_changed_ids.contains(item["id"])
    price_changed = InventoryState.price_changed_ids.contains(item["id"])
    stock_changed = InventoryState.stock_changed_ids.contains(item["id"])

    return rx.table.row(
        _item_select_cell(item["id"]),
        rx.table.cell(
            rx.hstack(
                rx.image(
                    src=item["image_url"],
                    width="44px",
                    height="44px",
                    border_radius="10px",
                    object_fit="cover",
                    opacity="0.72",
                ),
                rx.vstack(
                    rx.text(item["name"], weight="bold", size="2", color="#CBD5E1"),
                    rx.text(item["sku"], size="1", color="#94A3B8"),
                    spacing="0",
                ),
                spacing="3",
                align="center",
            )
        ),
        rx.table.cell(category_badge(item["category"])),
        rx.table.cell(
            rx.box(
                rx.text(item["price_fmt"], weight="bold", size="2", color="#FBBF24"),
                padding_x=rx.cond(price_changed, "6px", "0px"),
                border_radius="6px",
                background=rx.cond(price_changed, "rgba(251, 191, 36, 0.18)", "transparent"),
                display="inline-block",
                transition="all 0.2s ease",
            ),
        ),
        rx.table.cell(
            rx.vstack(
                rx.text(
                    f"{item['stock']} units",
                    weight="bold",
                    size="2",
                    color=rx.cond(stock_changed, "#34D399", "#E2E8F0"),
                ),
                rx.text(
                    f"Low ≤ {item['low_stock_threshold']} • Over ≥ {item['over_stock_threshold']}",
                    size="1",
                    color="#64748B",
                ),
                spacing="0",
                align="start",
            )
        ),
        rx.table.cell(stock_status_badge(item)),
        rx.table.cell(
            rx.skeleton(
                rx.box(
                    item_active_badge(item),
                    display="inline-flex",
                    border_radius="999px",
                    box_shadow=rx.cond(
                        status_changed, "0 0 0 2px rgba(245, 158, 11, 0.70)", "none"
                    ),
                    transition="box-shadow 0.2s ease",
                ),
                loading=is_restore_busy,
            )
        ),
        rx.table.cell(
            rx.hstack(
                rx.button(
                    rx.icon("archive-restore", size=13),
                    "Restore",
                    size="1",
                    variant="soft",
                    color_scheme="jade",
                    loading=is_restore_busy,
                    disabled=is_restore_busy,
                    on_click=InventoryState.restore_item(item["id"]),
                    cursor="pointer",
                ),
                rx.button(
                    rx.icon("pencil", size=13),
                    "Edit",
                    size="1",
                    variant="soft",
                    color_scheme="gray",
                    loading=is_edit_busy,
                    on_click=InventoryState.open_edit_modal(item),
                    cursor="pointer",
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=13),
                    size="1",
                    variant="soft",
                    color_scheme="red",
                    title="Move to Trash",
                    loading=is_trash_busy,
                    disabled=is_trash_busy,
                    on_click=InventoryState.move_item_to_trash(item["id"]),
                    cursor="pointer",
                ),
                spacing="2",
            )
        ),
        align="center",
    )


def _archived_inventory_section() -> rx.Component:
    return rx.vstack(
        rx.box(
            rx.flex(
                _clearable_search_input(
                    "Search archived products...",
                    InventoryState.archive_search_query,
                    InventoryState.set_archive_search_query,
                    InventoryState.clear_archive_search_query,
                    icon_color="#F59E0B",
                    max_w="360px",
                ),
                rx.hstack(
                    rx.select(
                        CATEGORIES,
                        value=InventoryState.archive_category,
                        on_change=InventoryState.set_archive_category,
                    ),
                    rx.spacer(),
                    _select_mode_toggle_button(),
                    rx.badge(
                        f"{InventoryState.archived_sku_count} Archived",
                        color_scheme="amber",
                        variant="soft",
                        size="2",
                    ),
                    width=rx.breakpoints(initial="100%", md="auto"),
                    flex=rx.breakpoints(initial="none", md="1"),
                    align="center",
                    spacing="2",
                ),
                direction=rx.breakpoints(initial="column", md="row"),
                align=rx.breakpoints(initial="stretch", md="center"),
                gap="3",
                width="100%",
            ),
            padding="16px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        _bulk_action_bar("archive"),
        rx.box(
            rx.cond(
                InventoryState.show_initial_skeleton,
                inventory_table_skeleton(4),
                rx.cond(
                    InventoryState.paginated_archived_items.length() > 0,
                    rx.vstack(
                        rx.box(
                            rx.table.root(
                                rx.table.header(
                                    rx.table.row(
                                        _select_all_header_cell(),
                                        rx.table.column_header_cell("Product"),
                                        rx.table.column_header_cell("Category"),
                                        rx.table.column_header_cell("Price"),
                                        rx.table.column_header_cell("Last Stock"),
                                        rx.table.column_header_cell("Stock Tag"),
                                        rx.table.column_header_cell("Status"),
                                        rx.table.column_header_cell("Actions"),
                                    )
                                ),
                                rx.table.body(
                                    rx.foreach(
                                        InventoryState.paginated_archived_items,
                                        _render_archived_row,
                                    )
                                ),
                                width="100%",
                                min_width="760px",
                            ),
                            width="100%",
                            overflow_x="auto",
                        ),
                        pagination_bar(
                            InventoryState.archive_page,
                            InventoryState.archive_total_pages,
                            InventoryState.prev_archive_page,
                            InventoryState.next_archive_page,
                        ),
                        spacing="2",
                        width="100%",
                    ),
                    rx.center(
                        rx.vstack(
                            rx.icon("archive", size=38, color="#334155"),
                            rx.text("No archived products", weight="bold", color="#CBD5E1"),
                            rx.text(
                                "Items archived from Active Inventory will appear here safely.",
                                size="2",
                                color="#64748B",
                                text_align="center",
                            ),
                            spacing="2",
                            align="center",
                            padding="36px",
                        ),
                        width="100%",
                    ),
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
    count = rx.match(
        status_label,
        ("Pending", InventoryState.pending_orders_count),
        ("Processing", InventoryState.processing_orders_count),
        ("Completed", InventoryState.completed_orders_count),
        ("Cancelled", InventoryState.cancelled_orders_count),
        InventoryState.total_orders_count,
    )
    return rx.button(
        f"{status_label} ({count})",
        size="1",
        radius="full",
        variant=rx.cond(selected, "solid", "soft"),
        color_scheme="indigo",
        on_click=InventoryState.set_order_status_filter(status_label),
        cursor="pointer",
    )


def _render_admin_order_row(order: OrderRecord) -> rx.Component:
    is_busy = InventoryState.mutating_order_id == order["id"]
    is_status_busy = is_busy & (InventoryState.mutating_order_action == "status")
    is_trash_busy = is_busy & (
        (InventoryState.mutating_order_action == "trash")
        | (InventoryState.mutating_order_action == "delete")
    )
    status_changed = InventoryState.order_status_changed_ids.contains(order["id"])

    return rx.table.row(
        _order_select_cell(order["id"]),
        rx.table.cell(
            rx.vstack(
                rx.hstack(
                    rx.text(
                        order["order_number"],
                        weight="bold",
                        size="2",
                        color="#34D399",
                        cursor="pointer",
                        _hover={"text_decoration": "underline"},
                        on_click=InventoryState.open_order_detail(order),
                    ),
                    rx.cond(
                        order["is_new_order"],
                        rx.badge("NEW", color_scheme="jade", variant="solid", size="1", radius="full"),
                        rx.fragment(),
                    ),
                    spacing="2",
                    align="center",
                ),
                rx.hstack(
                    rx.icon("clock", size=11, color="#64748B"),
                    rx.text(order["created_at_fmt"], size="1", color="#94A3B8"),
                    rx.cond(
                        order["created_at_ago"] != "",
                        rx.text(
                            f"• {order['created_at_ago']}",
                            size="1",
                            color="#818CF8",
                            weight="medium",
                        ),
                        rx.fragment(),
                    ),
                    spacing="1",
                    align="center",
                    wrap="wrap",
                ),
                spacing="1",
                align="start",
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
        rx.table.cell(
            rx.skeleton(
                rx.box(
                    order_status_badge(order),
                    display="inline-flex",
                    border_radius="999px",
                    box_shadow=rx.cond(
                        status_changed, "0 0 0 2px rgba(52, 211, 153, 0.70)", "none"
                    ),
                    transition="box-shadow 0.2s ease",
                ),
                loading=is_status_busy,
            )
        ),
        rx.table.cell(
            rx.hstack(
                rx.match(
                    order["status"],
                    (
                        "Pending",
                        rx.hstack(
                            rx.button(
                                rx.icon("play", size=12),
                                "Process",
                                size="1",
                                variant="soft",
                                color_scheme="blue",
                                loading=is_status_busy
                                & (InventoryState.mutating_order_target_status == "Processing"),
                                disabled=is_busy,
                                on_click=InventoryState.change_order_status(order["id"], "Processing"),
                                cursor="pointer",
                            ),
                            rx.button(
                                rx.icon("ban", size=12),
                                "Cancel",
                                size="1",
                                variant="soft",
                                color_scheme="red",
                                loading=is_status_busy
                                & (InventoryState.mutating_order_target_status == "Cancelled"),
                                disabled=is_busy,
                                on_click=InventoryState.change_order_status(order["id"], "Cancelled"),
                                cursor="pointer",
                            ),
                            spacing="1",
                            align="center",
                        ),
                    ),
                    (
                        "Processing",
                        rx.hstack(
                            rx.button(
                                rx.icon("check-check", size=12),
                                "Mark Delivered",
                                size="1",
                                variant="soft",
                                color_scheme="green",
                                loading=is_status_busy
                                & (InventoryState.mutating_order_target_status == "Completed"),
                                disabled=is_busy,
                                on_click=InventoryState.change_order_status(order["id"], "Completed"),
                                cursor="pointer",
                            ),
                            rx.button(
                                rx.icon("ban", size=12),
                                "Cancel",
                                size="1",
                                variant="soft",
                                color_scheme="red",
                                loading=is_status_busy
                                & (InventoryState.mutating_order_target_status == "Cancelled"),
                                disabled=is_busy,
                                on_click=InventoryState.change_order_status(order["id"], "Cancelled"),
                                cursor="pointer",
                            ),
                            spacing="1",
                            align="center",
                        ),
                    ),
                    (
                        "Completed",
                        rx.badge(
                            rx.hstack(
                                rx.icon("shield-check", size=12),
                                rx.text("Finalized"),
                                spacing="1",
                                align="center",
                            ),
                            color_scheme="green",
                            variant="surface",
                            size="1",
                        ),
                    ),
                    (
                        "Cancelled",
                        rx.button(
                            rx.icon("rotate-ccw", size=12),
                            "Reopen",
                            size="1",
                            variant="soft",
                            color_scheme="amber",
                            loading=is_status_busy
                            & (InventoryState.mutating_order_target_status == "Pending"),
                            disabled=is_busy,
                            on_click=InventoryState.change_order_status(order["id"], "Pending"),
                            cursor="pointer",
                        ),
                    ),
                    rx.fragment(),
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=13),
                    size="1",
                    variant="soft",
                    color_scheme="red",
                    title="Move to Trash",
                    loading=is_trash_busy,
                    disabled=is_trash_busy,
                    on_click=InventoryState.move_order_to_trash(order["id"]),
                    cursor="pointer",
                ),
                spacing="2",
                align="center",
            )
        ),
        align="center",
    )


def _orders_management_section() -> rx.Component:
    return rx.vstack(
        rx.box(
            rx.vstack(
                rx.flex(
                    _clearable_search_input(
                        "Search order #, customer, email, or address...",
                        InventoryState.order_search_query,
                        InventoryState.set_order_search_query,
                        InventoryState.clear_order_search_query,
                        max_w="360px",
                    ),
                    rx.hstack(
                        rx.select(
                            ORDER_SORT_OPTIONS,
                            value=InventoryState.order_sort_by,
                            on_change=InventoryState.set_order_sort_by,
                        ),
                        rx.spacer(),
                        _select_mode_toggle_button(),
                        rx.button(
                            rx.icon("download", size=14),
                            "Export CSV",
                            size="2",
                            variant="soft",
                            color_scheme="gray",
                            on_click=InventoryState.export_orders_csv,
                            cursor="pointer",
                        ),
                        width=rx.breakpoints(initial="100%", md="auto"),
                        flex=rx.breakpoints(initial="none", md="1"),
                        align="center",
                        spacing="2",
                        wrap="wrap",
                    ),
                    direction=rx.breakpoints(initial="column", md="row"),
                    align=rx.breakpoints(initial="stretch", md="center"),
                    gap="3",
                    width="100%",
                ),
                rx.hstack(
                    rx.foreach(ORDER_STATUS_FILTERS, _order_status_filter_pill),
                    spacing="2",
                    wrap="wrap",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            padding="14px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        _bulk_action_bar("orders"),
        rx.box(
            rx.cond(
                InventoryState.show_initial_skeleton,
                admin_orders_table_skeleton(5),
                rx.cond(
                    InventoryState.paginated_admin_orders.length() > 0,
                    rx.vstack(
                        rx.box(
                            rx.table.root(
                                rx.table.header(
                                    rx.table.row(
                                        _select_all_header_cell(),
                                        rx.table.column_header_cell("Order & Time"),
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


def _render_active_cart_row(cart_rec: ActiveCartSummary) -> rx.Component:
    is_updated = InventoryState.active_cart_changed_user_ids.contains(cart_rec["user_id"])
    return rx.table.row(
        rx.table.cell(
            rx.vstack(
                rx.text(cart_rec["full_name"], weight="bold", size="2", color="white"),
                rx.text(f"@{cart_rec['username']} • {cart_rec['email']}", size="1", color="#94A3B8"),
                rx.hstack(
                    rx.icon("map-pin", size=12, color="#34D399"),
                    rx.text(cart_rec["delivery_location"], size="1", color="#34D399"),
                    spacing="1",
                    align="center",
                ),
                spacing="0",
            )
        ),
        rx.table.cell(
            rx.text(cart_rec["items_summary"], size="2", color="#E2E8F0", max_width="360px"),
        ),
        rx.table.cell(
            rx.box(
                rx.text(
                    f"{cart_rec['total_items']} items",
                    weight="bold",
                    size="2",
                    color=rx.cond(is_updated, "#34D399", "white"),
                ),
                padding_x=rx.cond(is_updated, "6px", "0px"),
                border_radius="6px",
                background=rx.cond(is_updated, "rgba(52, 211, 153, 0.18)", "transparent"),
                border=rx.cond(
                    is_updated, "1px solid rgba(52, 211, 153, 0.70)", "1px solid transparent"
                ),
                display="inline-block",
                transition="all 0.2s ease",
            )
        ),
        rx.table.cell(
            rx.box(
                rx.text(cart_rec["total_amount_fmt"], weight="bold", size="2", color="#FBBF24"),
                padding_x=rx.cond(is_updated, "6px", "0px"),
                border_radius="6px",
                background=rx.cond(is_updated, "rgba(251, 191, 36, 0.18)", "transparent"),
                display="inline-block",
                transition="all 0.2s ease",
            )
        ),
        rx.table.cell(
            rx.badge("Not Checked Out", color_scheme="amber", variant="soft", radius="full", size="1")
        ),
        rx.table.cell(
            rx.text(cart_rec["updated_at_fmt"], size="1", color="#94A3B8"),
        ),
        align="center",
    )


def _active_carts_section() -> rx.Component:
    """Admin view tracking shoppers who added items to cart without checking out yet."""
    return rx.vstack(
        rx.box(
            rx.flex(
                _clearable_search_input(
                    "Search shopper, email, or cart item...",
                    InventoryState.active_cart_search_query,
                    InventoryState.set_active_cart_search_query,
                    InventoryState.clear_active_cart_search_query,
                    max_w="360px",
                ),
                rx.spacer(),
                rx.hstack(
                    rx.badge(
                        f"{InventoryState.active_carts_count} Active Carts",
                        color_scheme="amber",
                        variant="soft",
                        size="2",
                    ),
                    rx.badge(
                        f"Est. {InventoryState.active_carts_total_value_fmt}",
                        color_scheme="indigo",
                        variant="soft",
                        size="2",
                    ),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                ),
                direction=rx.breakpoints(initial="column", md="row"),
                align=rx.breakpoints(initial="stretch", md="center"),
                gap="3",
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
                InventoryState.show_initial_skeleton,
                active_carts_table_skeleton(4),
                rx.cond(
                    InventoryState.paginated_active_carts.length() > 0,
                    rx.vstack(
                        rx.box(
                            rx.table.root(
                                rx.table.header(
                                    rx.table.row(
                                        rx.table.column_header_cell("Shopper"),
                                        rx.table.column_header_cell("Items in Cart"),
                                        rx.table.column_header_cell("Quantity"),
                                        rx.table.column_header_cell("Est. Total"),
                                        rx.table.column_header_cell("Stage"),
                                        rx.table.column_header_cell("Last Updated"),
                                    )
                                ),
                                rx.table.body(
                                    rx.foreach(
                                        InventoryState.paginated_active_carts,
                                        _render_active_cart_row,
                                    )
                                ),
                                width="100%",
                                min_width="780px",
                            ),
                            width="100%",
                            overflow_x="auto",
                        ),
                        pagination_bar(
                            InventoryState.active_cart_page,
                            InventoryState.active_cart_total_pages,
                            InventoryState.prev_active_cart_page,
                            InventoryState.next_active_cart_page,
                        ),
                        spacing="2",
                        width="100%",
                    ),
                    rx.center(
                        rx.vstack(
                            rx.icon("shopping-cart", size=38, color="#334155"),
                            rx.text("No active carts", weight="bold", color="#CBD5E1"),
                            rx.text(
                                "Shoppers who add products without checking out will appear here.",
                                size="2",
                                color="#64748B",
                                text_align="center",
                            ),
                            spacing="2",
                            align="center",
                            padding="36px",
                        ),
                        width="100%",
                    ),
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


def _render_trashed_item_row(item: InventoryItem) -> rx.Component:
    is_busy = InventoryState.mutating_item_id == item["id"]
    is_restore_busy = is_busy & (InventoryState.mutating_item_action == "restore")
    is_delete_busy = is_busy & (InventoryState.mutating_item_action == "delete")

    return rx.table.row(
        _item_select_cell(item["id"]),
        rx.table.cell(
            rx.hstack(
                rx.image(
                    src=item["image_url"],
                    width="42px",
                    height="42px",
                    border_radius="10px",
                    object_fit="cover",
                    opacity="0.65",
                ),
                rx.vstack(
                    rx.text(item["name"], weight="bold", size="2", color="#CBD5E1"),
                    rx.text(item["sku"], size="1", color="#94A3B8"),
                    spacing="0",
                ),
                spacing="3",
                align="center",
            )
        ),
        rx.table.cell(category_badge(item["category"])),
        rx.table.cell(rx.text(item["price_fmt"], weight="bold", size="2", color="#FBBF24")),
        rx.table.cell(rx.text(f"{item['stock']} units", size="2", color="#CBD5E1")),
        rx.table.cell(item_active_badge(item)),
        rx.table.cell(
            rx.hstack(
                rx.button(
                    rx.icon("rotate-ccw", size=13),
                    "Restore",
                    size="1",
                    variant="soft",
                    color_scheme="jade",
                    loading=is_restore_busy,
                    disabled=is_busy,
                    on_click=InventoryState.restore_trashed_item(item["id"]),
                    cursor="pointer",
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=13),
                    size="1",
                    variant="solid",
                    color_scheme="red",
                    title="Delete Permanently",
                    loading=is_delete_busy,
                    disabled=is_busy,
                    on_click=InventoryState.confirm_delete_item(item),
                    cursor="pointer",
                ),
                spacing="2",
                align="center",
            )
        ),
        align="center",
    )


def _render_trashed_order_row(order: OrderRecord) -> rx.Component:
    is_busy = InventoryState.mutating_order_id == order["id"]
    is_restore_busy = is_busy & (InventoryState.mutating_order_action == "restore")
    is_delete_busy = is_busy & (InventoryState.mutating_order_action == "delete")

    return rx.table.row(
        _order_select_cell(order["id"]),
        rx.table.cell(
            rx.vstack(
                rx.text(
                    order["order_number"],
                    weight="bold",
                    size="2",
                    color="#CBD5E1",
                    cursor="pointer",
                    _hover={"text_decoration": "underline"},
                    on_click=InventoryState.open_order_detail(order),
                ),
                rx.hstack(
                    rx.icon("clock", size=11, color="#64748B"),
                    rx.text(order["created_at_fmt"], size="1", color="#94A3B8"),
                    rx.cond(
                        order["created_at_ago"] != "",
                        rx.text(f"• {order['created_at_ago']}", size="1", color="#818CF8"),
                        rx.fragment(),
                    ),
                    spacing="1",
                    align="center",
                    wrap="wrap",
                ),
                spacing="1",
                align="start",
            )
        ),
        rx.table.cell(
            rx.vstack(
                rx.text(order["customer_name"], weight="bold", size="2", color="white"),
                rx.text(order["customer_email"], size="1", color="#94A3B8"),
                spacing="0",
            )
        ),
        rx.table.cell(rx.text(order["items_summary"], size="2", color="#CBD5E1", max_width="300px")),
        rx.table.cell(rx.text(order["total_amount_fmt"], weight="bold", size="2", color="#FBBF24")),
        rx.table.cell(order_status_badge(order)),
        rx.table.cell(
            rx.hstack(
                rx.button(
                    rx.icon("rotate-ccw", size=13),
                    "Restore",
                    size="1",
                    variant="soft",
                    color_scheme="jade",
                    loading=is_restore_busy,
                    disabled=is_busy,
                    on_click=InventoryState.restore_trashed_order(order["id"]),
                    cursor="pointer",
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=13),
                    size="1",
                    variant="solid",
                    color_scheme="red",
                    title="Delete Permanently",
                    loading=is_delete_busy,
                    disabled=is_busy,
                    on_click=InventoryState.confirm_delete_order(order),
                    cursor="pointer",
                ),
                spacing="2",
                align="center",
            )
        ),
        align="center",
    )


def _trash_bin_section() -> rx.Component:
    """Admin Trash Bin showing soft-deleted products and orders with Restore & Permanent Delete."""
    is_products = InventoryState.trash_sub_tab == "products"
    return rx.vstack(
        rx.box(
            rx.vstack(
                rx.flex(
                    _clearable_search_input(
                        "Search trashed products or orders...",
                        InventoryState.trash_search_query,
                        InventoryState.set_trash_search_query,
                        InventoryState.clear_trash_search_query,
                        icon_color="#EF4444",
                        max_w="360px",
                    ),
                    rx.hstack(
                        rx.spacer(),
                        _select_mode_toggle_button(),
                        rx.button(
                            rx.icon("trash-2", size=14),
                            "Empty Trash",
                            size="2",
                            variant="soft",
                            color_scheme="red",
                            disabled=InventoryState.total_trash_count == 0,
                            on_click=InventoryState.open_empty_trash_modal,
                            cursor="pointer",
                        ),
                        width=rx.breakpoints(initial="100%", md="auto"),
                        flex=rx.breakpoints(initial="none", md="1"),
                        align="center",
                        spacing="2",
                    ),
                    direction=rx.breakpoints(initial="column", md="row"),
                    align=rx.breakpoints(initial="stretch", md="center"),
                    gap="3",
                    width="100%",
                ),
                rx.hstack(
                    rx.button(
                        rx.icon("package", size=14),
                        f"Products ({InventoryState.trashed_items_count})",
                        size="1",
                        radius="full",
                        variant=rx.cond(is_products, "solid", "soft"),
                        color_scheme="indigo",
                        on_click=InventoryState.set_trash_sub_tab("products"),
                        cursor="pointer",
                    ),
                    rx.button(
                        rx.icon("shopping-bag", size=14),
                        f"Orders ({InventoryState.trashed_orders_count})",
                        size="1",
                        radius="full",
                        variant=rx.cond(~is_products, "solid", "soft"),
                        color_scheme="indigo",
                        on_click=InventoryState.set_trash_sub_tab("orders"),
                        cursor="pointer",
                    ),
                    spacing="2",
                    wrap="wrap",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            padding="14px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        rx.cond(
            is_products,
            _bulk_action_bar("trash_products"),
            _bulk_action_bar("trash_orders"),
        ),
        rx.box(
            rx.cond(
                InventoryState.show_initial_skeleton,
                rx.cond(
                    is_products,
                    inventory_table_skeleton(4),
                    admin_orders_table_skeleton(4),
                ),
                rx.cond(
                    is_products,
                    rx.cond(
                        InventoryState.paginated_trashed_items.length() > 0,
                        rx.vstack(
                            rx.box(
                                rx.table.root(
                                    rx.table.header(
                                        rx.table.row(
                                            _select_all_header_cell(),
                                            rx.table.column_header_cell("Product"),
                                            rx.table.column_header_cell("Category"),
                                            rx.table.column_header_cell("Price"),
                                            rx.table.column_header_cell("Stock"),
                                            rx.table.column_header_cell("Status"),
                                            rx.table.column_header_cell("Actions"),
                                        )
                                    ),
                                    rx.table.body(
                                        rx.foreach(
                                            InventoryState.paginated_trashed_items,
                                            _render_trashed_item_row,
                                        )
                                    ),
                                    width="100%",
                                    min_width="720px",
                                ),
                                width="100%",
                                overflow_x="auto",
                            ),
                            pagination_bar(
                                InventoryState.trash_page,
                                InventoryState.trash_total_pages,
                                InventoryState.prev_trash_page,
                                InventoryState.next_trash_page,
                            ),
                            spacing="2",
                            width="100%",
                        ),
                        rx.center(
                            rx.vstack(
                                rx.icon("trash-2", size=38, color="#334155"),
                                rx.text("No trashed products", weight="bold", color="#CBD5E1"),
                                rx.text(
                                    "Products deleted from Inventory or Archive will appear here.",
                                    size="2",
                                    color="#64748B",
                                    text_align="center",
                                ),
                                spacing="2",
                                align="center",
                                padding="36px",
                            ),
                            width="100%",
                        ),
                    ),
                    rx.cond(
                        InventoryState.paginated_trashed_orders.length() > 0,
                        rx.vstack(
                            rx.box(
                                rx.table.root(
                                    rx.table.header(
                                        rx.table.row(
                                            _select_all_header_cell(),
                                            rx.table.column_header_cell("Order & Time"),
                                            rx.table.column_header_cell("Customer"),
                                            rx.table.column_header_cell("Items"),
                                            rx.table.column_header_cell("Total"),
                                            rx.table.column_header_cell("Status"),
                                            rx.table.column_header_cell("Actions"),
                                        )
                                    ),
                                    rx.table.body(
                                        rx.foreach(
                                            InventoryState.paginated_trashed_orders,
                                            _render_trashed_order_row,
                                        )
                                    ),
                                    width="100%",
                                    min_width="780px",
                                ),
                                width="100%",
                                overflow_x="auto",
                            ),
                            pagination_bar(
                                InventoryState.trash_page,
                                InventoryState.trash_total_pages,
                                InventoryState.prev_trash_page,
                                InventoryState.next_trash_page,
                            ),
                            spacing="2",
                            width="100%",
                        ),
                        rx.center(
                            rx.vstack(
                                rx.icon("trash-2", size=38, color="#334155"),
                                rx.text("No trashed orders", weight="bold", color="#CBD5E1"),
                                rx.text(
                                    "Orders moved to Trash will appear here.",
                                    size="2",
                                    color="#64748B",
                                    text_align="center",
                                ),
                                spacing="2",
                                align="center",
                                padding="36px",
                            ),
                            width="100%",
                        ),
                    ),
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


def _dark_chart_tooltip() -> rx.Component:
    return rx.recharts.graphing_tooltip(
        content_style={
            "backgroundColor": "#0F1624",
            "border": "1px solid #2D3D5C",
            "borderRadius": "10px",
            "color": "#F8FAFC",
            "fontSize": "12px",
        },
        label_style={"color": "#94A3B8", "fontWeight": "bold"},
    )


def _analytics_chart_card(
    title: str,
    subtitle: str,
    badge_text: rx.Var | str,
    badge_color: str,
    chart_body: rx.Component,
) -> rx.Component:
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.vstack(
                    rx.text(title, size="3", weight="bold", color="white"),
                    rx.text(subtitle, size="1", color="#94A3B8"),
                    spacing="0",
                    align="start",
                ),
                rx.spacer(),
                rx.badge(badge_text, color_scheme=badge_color, variant="soft", size="1", radius="full"),
                width="100%",
                align="center",
                wrap="wrap",
                spacing="2",
            ),
            rx.box(chart_body, width="100%", min_width="0"),
            spacing="3",
            width="100%",
        ),
        padding="16px",
        border_radius="14px",
        background="#151D2E",
        border="1px solid #24314A",
        width="100%",
        min_width="0",
    )


def _analytics_section() -> rx.Component:
    """Reactive Recharts Admin Analytics backed by cached state vars & async background refresh."""
    return rx.vstack(
        rx.box(
            rx.flex(
                rx.hstack(
                    rx.icon("chart-column", size=17, color="#818CF8"),
                    rx.text("Store Performance & Inventory Charts", size="2", weight="bold", color="white"),
                    rx.cond(
                        InventoryState.analytics_last_updated != "",
                        rx.text(
                            f"• Updated {InventoryState.analytics_last_updated}",
                            size="1",
                            color="#64748B",
                        ),
                        rx.fragment(),
                    ),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                ),
                rx.spacer(),
                rx.button(
                    rx.icon("refresh-cw", size=14),
                    "Refresh",
                    size="2",
                    variant="soft",
                    color_scheme="indigo",
                    loading=InventoryState.is_refreshing_analytics,
                    disabled=InventoryState.is_refreshing_analytics,
                    on_click=InventoryState.sync_analytics_background,
                    cursor="pointer",
                ),
                direction=rx.breakpoints(initial="column", sm="row"),
                align=rx.breakpoints(initial="stretch", sm="center"),
                gap="3",
                width="100%",
            ),
            padding="14px 16px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        rx.cond(
            InventoryState.analytics_error != "",
            rx.callout(
                rx.hstack(
                    rx.text(InventoryState.analytics_error, size="2"),
                    rx.spacer(),
                    rx.button(
                        "Retry",
                        size="1",
                        variant="soft",
                        color_scheme="red",
                        on_click=InventoryState.sync_analytics_background,
                        cursor="pointer",
                    ),
                    width="100%",
                    align="center",
                ),
                icon="triangle-alert",
                color_scheme="red",
                size="1",
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.cond(
            InventoryState.show_initial_skeleton,
            analytics_charts_skeleton(),
            rx.grid(
                # 1. Revenue Trend Area Chart
                _analytics_chart_card(
                    "Daily COD Revenue",
                    "Gross non-cancelled order revenue over time (₱)",
                    InventoryState.total_revenue_fmt,
                    "indigo",
                    rx.cond(
                        InventoryState.revenue_trend_chart_data.length() > 0,
                        rx.recharts.area_chart(
                            rx.recharts.area(
                                data_key="revenue",
                                name="Revenue (₱)",
                                stroke="#818CF8",
                                fill="#6366F1",
                                fill_opacity=0.28,
                                type_="monotone",
                                stroke_width=2,
                            ),
                            rx.recharts.x_axis(data_key="date", stroke="#64748B", font_size=11),
                            rx.recharts.y_axis(stroke="#64748B", font_size=11, width=54),
                            rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#24314A"),
                            _dark_chart_tooltip(),
                            data=InventoryState.revenue_trend_chart_data,
                            width="100%",
                            height=240,
                        ),
                        rx.center(
                            rx.text("No revenue data yet", size="2", color="#64748B"),
                            height="240px",
                            width="100%",
                        ),
                    ),
                ),
                # 2. Inventory Stock Units by Category Bar Chart
                _analytics_chart_card(
                    "Stock by Category",
                    "Active warehouse units grouped by category",
                    f"{InventoryState.total_units_in_stock} units",
                    "jade",
                    rx.recharts.bar_chart(
                        rx.recharts.bar(
                            data_key="stock",
                            name="Units in Stock",
                            fill="#10B981",
                            radius=[6, 6, 0, 0],
                        ),
                        rx.recharts.x_axis(data_key="category", stroke="#64748B", font_size=11),
                        rx.recharts.y_axis(stroke="#64748B", font_size=11, width=42),
                        rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#24314A"),
                        _dark_chart_tooltip(),
                        data=InventoryState.category_stock_chart_data,
                        width="100%",
                        height=240,
                    ),
                ),
                # 3. Stock Health Donut Chart
                _analytics_chart_card(
                    "Stock Health Distribution",
                    "Active SKUs across stock status thresholds",
                    f"{InventoryState.active_sku_count} SKUs",
                    "amber",
                    rx.vstack(
                        rx.cond(
                            InventoryState.stock_health_chart_data.length() > 0,
                            rx.recharts.pie_chart(
                                rx.recharts.pie(
                                    data=InventoryState.stock_health_chart_data,
                                    data_key="value",
                                    name_key="name",
                                    inner_radius="52%",
                                    outer_radius="82%",
                                    padding_angle=3,
                                    stroke="#151D2E",
                                ),
                                _dark_chart_tooltip(),
                                width="100%",
                                height=205,
                            ),
                            rx.center(
                                rx.text("No active products", size="2", color="#64748B"),
                                height="205px",
                                width="100%",
                            ),
                        ),
                        rx.hstack(
                            rx.badge(
                                f"Optimal: {InventoryState.optimal_stock_count}",
                                color_scheme="teal",
                                variant="soft",
                                size="1",
                            ),
                            rx.badge(
                                f"Low / Out: {InventoryState.low_stock_count}",
                                color_scheme="amber",
                                variant="soft",
                                size="1",
                            ),
                            rx.badge(
                                f"Over-Stock: {InventoryState.over_stock_count}",
                                color_scheme="purple",
                                variant="soft",
                                size="1",
                            ),
                            spacing="2",
                            wrap="wrap",
                            justify="center",
                            width="100%",
                        ),
                        spacing="2",
                        width="100%",
                    ),
                ),
                # 4. Orders by Fulfillment Stage Bar Chart
                _analytics_chart_card(
                    "Orders by Status",
                    "Active order pipeline across fulfillment stages",
                    f"{InventoryState.total_orders_count} orders",
                    "blue",
                    rx.recharts.bar_chart(
                        rx.recharts.bar(
                            data_key="orders",
                            name="Orders",
                            fill="#6366F1",
                            radius=[6, 6, 0, 0],
                        ),
                        rx.recharts.x_axis(data_key="status", stroke="#64748B", font_size=11),
                        rx.recharts.y_axis(
                            stroke="#64748B",
                            font_size=11,
                            width=36,
                            allow_decimals=False,
                        ),
                        rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#24314A"),
                        _dark_chart_tooltip(),
                        data=InventoryState.order_status_chart_data,
                        width="100%",
                        height=240,
                    ),
                ),
                columns=rx.breakpoints(initial="1", lg="2"),
                spacing="4",
                width="100%",
            ),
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
        delete_order_confirmation_modal(),
        empty_trash_confirmation_modal(),
        admin_order_detail_modal(),
        admin_pin_settings_modal(),
        rx.box(
            rx.vstack(
                rx.hstack(
                    rx.heading(
                        rx.match(
                            InventoryState.admin_active_tab,
                            ("inventory", "Inventory"),
                            ("archive", "Archive"),
                            ("carts", "Active Carts"),
                            ("analytics", "Analytics"),
                            ("trash", "Trash"),
                            "Orders",
                        ),
                        size="5",
                        weight="bold",
                        color="white",
                    ),
                    rx.spacer(),
                    _top_trash_icon_button(),
                    width="100%",
                    align="center",
                ),
                rx.cond(
                    InventoryState.show_initial_skeleton,
                    kpi_grid_skeleton(),
                    rx.grid(
                        _kpi_tile(
                            "Products",
                            f"{InventoryState.active_sku_count} Active",
                            f"{InventoryState.total_units_in_stock} units • {InventoryState.archived_sku_count} archived",
                            "boxes",
                            "#818CF8",
                            InventoryState.jump_to_inventory_all,
                        ),
                        _kpi_tile(
                            "Stock Value",
                            InventoryState.total_inventory_value_fmt,
                            f"{InventoryState.active_carts_count} active carts ({InventoryState.active_carts_total_value_fmt})",
                            "philippine-peso",
                            "#FBBF24",
                            InventoryState.jump_to_active_carts,
                        ),
                        _kpi_tile(
                            "Stock Alerts",
                            f"{InventoryState.low_stock_count} Low / Out",
                            f"{InventoryState.over_stock_count} Over-Stock",
                            "triangle-alert",
                            "#F59E0B",
                            InventoryState.jump_to_low_stock,
                        ),
                        _kpi_tile(
                            "Collected Revenue",
                            InventoryState.completed_revenue_fmt,
                            f"{InventoryState.pending_revenue_fmt} pending COD ({InventoryState.pending_orders_count} pending)",
                            "trending-up",
                            "#34D399",
                            InventoryState.jump_to_pending_orders,
                        ),
                        columns=rx.breakpoints(initial="1", sm="2", lg="4"),
                        spacing="3",
                        width="100%",
                    ),
                ),
                rx.match(
                    InventoryState.admin_active_tab,
                    ("inventory", _inventory_management_section()),
                    ("archive", _archived_inventory_section()),
                    ("carts", _active_carts_section()),
                    ("analytics", _analytics_section()),
                    ("trash", _trash_bin_section()),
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
