"""Nexoria Left Side Panel & Reusable Pagination Component."""

import reflex as rx

from it_elective_project.state.auth_state import AuthState
from it_elective_project.state.cart_state import CartState
from it_elective_project.state.inventory_state import InventoryState


def nexoria_brand_logo(size: str = "5", show_store_badge: bool = True) -> rx.Component:
    """Nexoria geometric emblem and Indigo-Emerald brand mark."""
    return rx.hstack(
        rx.box(
            rx.icon("hexagon", size=20, color="white"),
            padding="8px",
            border_radius="12px",
            background="linear-gradient(135deg, #6366F1 0%, #10B981 100%)",
            box_shadow="0 4px 16px rgba(99, 102, 241, 0.38)",
            border="1px solid rgba(255, 255, 255, 0.18)",
        ),
        rx.hstack(
            rx.text(
                "Nexoria",
                size=size,
                weight="bold",
                color="white",
                letter_spacing="-0.03em",
            ),
            rx.cond(
                show_store_badge,
                rx.box(
                    rx.text("Store", size="1", weight="bold", color="white"),
                    padding_x="8px",
                    padding_y="2px",
                    border_radius="6px",
                    background="linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                ),
                rx.fragment(),
            ),
            spacing="2",
            align="center",
        ),
        spacing="3",
        align="center",
    )


def _nav_button(
    icon_name: str,
    label: str,
    is_active: rx.Var[bool] | bool,
    on_click_handler,
    badge_val: rx.Var[int] | None = None,
) -> rx.Component:
    return rx.box(
        rx.hstack(
            rx.icon(
                icon_name,
                size=19,
                color=rx.cond(is_active, "#818CF8", "#94A3B8"),
            ),
            rx.text(
                label,
                size="3",
                weight=rx.cond(is_active, "bold", "medium"),
                color=rx.cond(is_active, "#A5B4FC", "#E2E8F0"),
            ),
            rx.spacer(),
            rx.cond(
                badge_val is not None,
                rx.box(
                    rx.text(badge_val, size="1", weight="bold", color="white"),
                    padding_x="8px",
                    padding_y="1px",
                    border_radius="999px",
                    background=rx.cond(is_active, "#6366F1", "#24314A"),
                ),
                rx.fragment(),
            ),
            width="100%",
            align="center",
            spacing="3",
        ),
        padding_x="14px",
        padding_y="11px",
        border_radius="12px",
        background=rx.cond(is_active, "rgba(99, 102, 241, 0.16)", "transparent"),
        border=rx.cond(
            is_active,
            "1px solid rgba(129, 140, 248, 0.38)",
            "1px solid transparent",
        ),
        cursor="pointer",
        _hover={"background": "rgba(148, 163, 184, 0.08)"},
        on_click=on_click_handler,
        width="100%",
    )


def nexoria_sidebar(context: str = "shop") -> rx.Component:
    """Fixed Nexoria Left Side Navigation Panel."""
    is_admin_ctx = context == "admin"
    return rx.vstack(
        # Brand Header (Admin shows Nexoria; Store shows Nexoria Store)
        rx.box(
            nexoria_brand_logo(show_store_badge=not is_admin_ctx),
            padding_x="8px",
            padding_bottom="12px",
            width="100%",
        ),
        rx.divider(border_color="#1E293B"),
        # Navigation Links (Admin strictly shows Inventory and Orders only)
        rx.cond(
            is_admin_ctx,
            rx.vstack(
                rx.text(
                    "MANAGEMENT",
                    size="1",
                    weight="bold",
                    color="#64748B",
                    padding_x="10px",
                    padding_top="8px",
                ),
                _nav_button(
                    "package",
                    "Inventory",
                    InventoryState.admin_active_tab == "inventory",
                    InventoryState.set_admin_active_tab("inventory"),
                    InventoryState.total_sku_count,
                ),
                _nav_button(
                    "shopping-bag",
                    "Orders",
                    InventoryState.admin_active_tab == "orders",
                    InventoryState.set_admin_active_tab("orders"),
                    InventoryState.total_orders_count,
                ),
                spacing="2",
                width="100%",
            ),
            rx.vstack(
                rx.text(
                    "MARKETPLACE",
                    size="1",
                    weight="bold",
                    color="#64748B",
                    padding_x="10px",
                    padding_top="8px",
                ),
                _nav_button(
                    "compass",
                    "Explore Store",
                    CartState.shop_active_tab == "catalog",
                    CartState.set_shop_active_tab("catalog"),
                    None,
                ),
                _nav_button(
                    "receipt",
                    "My Orders",
                    CartState.shop_active_tab == "orders",
                    [
                        CartState.set_shop_active_tab("orders"),
                        CartState.load_user_orders,
                    ],
                    CartState.user_orders.length(),
                ),
                spacing="2",
                width="100%",
            ),
        ),
        rx.spacer(),
        # Profile & Sign Out Footer
        rx.box(
            rx.vstack(
                rx.hstack(
                    rx.center(
                        rx.text(AuthState.user_initial, weight="bold", size="2", color="white"),
                        width="36px",
                        height="36px",
                        border_radius="999px",
                        background="linear-gradient(135deg, #6366F1 0%, #10B981 100%)",
                    ),
                    rx.vstack(
                        rx.text(
                            AuthState.current_full_name,
                            size="2",
                            weight="bold",
                            color="white",
                            max_width="130px",
                            truncate=True,
                        ),
                        rx.text(
                            f"@{AuthState.current_username}",
                            size="1",
                            color="#94A3B8",
                            max_width="130px",
                            truncate=True,
                        ),
                        spacing="0",
                        align="start",
                    ),
                    spacing="3",
                    align="center",
                    width="100%",
                ),
                rx.cond(
                    ~is_admin_ctx,
                    rx.box(
                        rx.vstack(
                            rx.hstack(
                                rx.icon("map-pin", size=13, color="#34D399"),
                                rx.text(
                                    rx.cond(
                                        AuthState.current_delivery_location != "",
                                        AuthState.current_delivery_location,
                                        "Set Delivery Location",
                                    ),
                                    size="1",
                                    weight="medium",
                                    color="white",
                                    truncate=True,
                                    max_width="155px",
                                ),
                                spacing="1",
                                align="center",
                                width="100%",
                            ),
                            rx.hstack(
                                rx.icon("banknote", size=13, color="#818CF8"),
                                rx.text(
                                    "Cash on Delivery (COD)",
                                    size="1",
                                    color="#94A3B8",
                                ),
                                spacing="1",
                                align="center",
                            ),
                            spacing="1",
                            align="start",
                            width="100%",
                        ),
                        padding="8px 10px",
                        border_radius="10px",
                        background="#1B253A",
                        border="1px solid #2D3D5C",
                        cursor="pointer",
                        on_click=AuthState.open_onboarding_modal,
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.button(
                    rx.icon("log-out", size=15),
                    "Log Out",
                    width="100%",
                    size="2",
                    variant="soft",
                    color_scheme="indigo",
                    loading=AuthState.is_logging_out,
                    on_click=AuthState.handle_logout,
                    cursor="pointer",
                ),
                spacing="3",
                width="100%",
            ),
            padding="12px",
            border_radius="14px",
            background="#151D2E",
            border="1px solid #24314A",
            width="100%",
        ),
        width="235px",
        min_width="235px",
        height="100vh",
        padding="18px 14px",
        background="#0F1624",
        border_right="1px solid #1E293B",
        spacing="3",
        overflow="hidden",
    )


def pagination_bar(
    current_page: rx.Var[int],
    total_pages: rx.Var[int],
    on_prev,
    on_next,
) -> rx.Component:
    """Nexoria-styled pagination controls for grids and tables."""
    return rx.hstack(
        rx.button(
            rx.icon("chevron-left", size=16),
            "Prev",
            size="2",
            variant="soft",
            color_scheme="gray",
            disabled=current_page <= 1,
            on_click=on_prev,
            cursor="pointer",
        ),
        rx.box(
            rx.text(
                f"Page {current_page} of {total_pages}",
                size="2",
                weight="bold",
                color="white",
            ),
            padding_x="16px",
            padding_y="6px",
            border_radius="999px",
            background="#151D2E",
            border="1px solid #2D3D5C",
        ),
        rx.button(
            "Next",
            rx.icon("chevron-right", size=16),
            size="2",
            variant="soft",
            color_scheme="indigo",
            disabled=current_page >= total_pages,
            on_click=on_next,
            cursor="pointer",
        ),
        justify="center",
        align="center",
        spacing="3",
        width="100%",
        padding_y="12px",
    )
