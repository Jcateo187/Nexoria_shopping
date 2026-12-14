"""Nexoria Responsive Navigation (Desktop Sidebar, Mobile Top Bar & Slide-Out Drawer) and Pagination."""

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
            flex_shrink="0",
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
    badge_loading: rx.Var[bool] | bool = False,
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
                rx.skeleton(
                    rx.box(
                        rx.text(badge_val, size="1", weight="bold", color="white"),
                        padding_x="8px",
                        padding_y="1px",
                        border_radius="999px",
                        background=rx.cond(is_active, "#6366F1", "#24314A"),
                    ),
                    loading=badge_loading,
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


def _sidebar_inner_content(context: str = "shop", is_drawer: bool = False) -> rx.Component:
    """Shared sidebar interior used by both desktop fixed sidebar and mobile slide-out drawer."""
    is_admin_ctx = context == "admin"

    shop_catalog_click = (
        [CartState.set_shop_active_tab("catalog"), InventoryState.close_mobile_nav]
        if is_drawer
        else CartState.set_shop_active_tab("catalog")
    )
    shop_orders_click = (
        [
            CartState.set_shop_active_tab("orders"),
            CartState.load_user_orders,
            InventoryState.close_mobile_nav,
        ]
        if is_drawer
        else [CartState.set_shop_active_tab("orders"), CartState.load_user_orders]
    )
    location_click = (
        [InventoryState.close_mobile_nav, AuthState.open_onboarding_modal]
        if is_drawer
        else AuthState.open_onboarding_modal
    )
    logout_click = (
        [InventoryState.close_mobile_nav, AuthState.handle_logout]
        if is_drawer
        else AuthState.handle_logout
    )

    return rx.vstack(
        # Brand Header (plus Close button when rendered in mobile drawer)
        rx.hstack(
            nexoria_brand_logo(show_store_badge=not is_admin_ctx),
            rx.spacer(),
            rx.cond(
                is_drawer,
                rx.icon_button(
                    rx.icon("x", size=18),
                    size="2",
                    variant="ghost",
                    color_scheme="gray",
                    on_click=InventoryState.close_mobile_nav,
                    cursor="pointer",
                ),
                rx.fragment(),
            ),
            padding_x="6px",
            padding_bottom="10px",
            width="100%",
            align="center",
        ),
        rx.divider(border_color="#1E293B"),
        # Navigation Links (Admin shows Active Inventory, Product Archive, and Orders)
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
                    InventoryState.active_sku_count,
                    InventoryState.show_initial_skeleton,
                ),
                _nav_button(
                    "archive",
                    "Archive",
                    InventoryState.admin_active_tab == "archive",
                    InventoryState.set_admin_active_tab("archive"),
                    InventoryState.archived_sku_count,
                    InventoryState.show_initial_skeleton,
                ),
                _nav_button(
                    "shopping-bag",
                    "Orders",
                    InventoryState.admin_active_tab == "orders",
                    InventoryState.set_admin_active_tab("orders"),
                    InventoryState.total_orders_count,
                    InventoryState.show_initial_skeleton,
                ),
                _nav_button(
                    "shopping-cart",
                    "Active Carts",
                    InventoryState.admin_active_tab == "carts",
                    InventoryState.set_admin_active_tab("carts"),
                    InventoryState.active_carts_count,
                    InventoryState.show_initial_skeleton,
                ),
                _nav_button(
                    "chart-column",
                    "Analytics",
                    InventoryState.admin_active_tab == "analytics",
                    InventoryState.open_analytics_tab,
                    None,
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
                    shop_catalog_click,
                    None,
                ),
                _nav_button(
                    "receipt",
                    "My Orders",
                    CartState.shop_active_tab == "orders",
                    shop_orders_click,
                    CartState.user_orders.length(),
                    CartState.show_orders_skeleton,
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
                        flex_shrink="0",
                    ),
                    rx.vstack(
                        rx.text(
                            AuthState.current_full_name,
                            size="2",
                            weight="bold",
                            color="white",
                            max_width="140px",
                            truncate=True,
                        ),
                        rx.text(
                            f"@{AuthState.current_username}",
                            size="1",
                            color="#94A3B8",
                            max_width="140px",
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
                                    max_width="160px",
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
                        on_click=location_click,
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    is_admin_ctx,
                    rx.button(
                        rx.icon("key-round", size=14),
                        "Admin Sign-Up PIN",
                        width="100%",
                        size="2",
                        variant="outline",
                        color_scheme="gray",
                        on_click=InventoryState.open_admin_pin_modal,
                        cursor="pointer",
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
                    on_click=logout_click,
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
        width="100%",
        height="100%",
        spacing="3",
        overflow_y="auto",
    )


def nexoria_sidebar(context: str = "shop") -> rx.Component:
    """Fixed Desktop Left Side Navigation Panel (hidden on mobile/tablet < 1024px)."""
    return rx.box(
        _sidebar_inner_content(context=context, is_drawer=False),
        display=rx.breakpoints(initial="none", lg="flex"),
        flex_direction="column",
        width="235px",
        min_width="235px",
        height="100dvh",
        padding="18px 14px",
        background="#0F1624",
        border_right="1px solid #1E293B",
        overflow="hidden",
        flex_shrink="0",
    )


def mobile_top_navbar(context: str = "shop") -> rx.Component:
    """Responsive Top Header Bar shown on Mobile & Tablet (< 1024px)."""
    is_admin_ctx = context == "admin"
    return rx.box(
        rx.hstack(
            rx.icon_button(
                rx.icon("menu", size=20),
                size="2",
                variant="soft",
                color_scheme="indigo",
                on_click=InventoryState.toggle_mobile_nav,
                cursor="pointer",
            ),
            nexoria_brand_logo(size="4", show_store_badge=not is_admin_ctx),
            rx.spacer(),
            rx.cond(
                is_admin_ctx,
                rx.hstack(
                    rx.box(
                        rx.icon_button(
                            rx.icon("trash-2", size=16),
                            size="2",
                            variant=rx.cond(
                                InventoryState.admin_active_tab == "trash", "solid", "soft"
                            ),
                            color_scheme=rx.cond(
                                InventoryState.admin_active_tab == "trash", "red", "gray"
                            ),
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
                                border="1px solid #0F1624",
                                pointer_events="none",
                            ),
                            rx.fragment(),
                        ),
                        position="relative",
                    ),
                    rx.button(
                        rx.icon("plus", size=15),
                        "Add",
                        size="2",
                        style={
                            "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                            "color": "white",
                            "fontWeight": "bold",
                            "cursor": "pointer",
                        },
                        on_click=InventoryState.open_create_modal,
                    ),
                    spacing="2",
                    align="center",
                ),
                rx.button(
                    rx.icon("shopping-bag", size=16),
                    rx.text("Cart", size="2", weight="bold"),
                    rx.skeleton(
                        rx.box(
                            rx.text(
                                CartState.cart_total_items,
                                size="1",
                                weight="bold",
                                color="#070B14",
                            ),
                            padding_x="7px",
                            padding_y="1px",
                            border_radius="999px",
                            background="#34D399",
                        ),
                        loading=CartState.show_cart_skeleton,
                    ),
                    size="2",
                    variant="soft",
                    color_scheme="indigo",
                    on_click=CartState.toggle_mobile_cart,
                    cursor="pointer",
                ),
            ),
            width="100%",
            align="center",
            spacing="3",
        ),
        display=rx.breakpoints(initial="flex", lg="none"),
        align_items="center",
        width="100%",
        padding_x="14px",
        padding_y="10px",
        background="#0F1624",
        border_bottom="1px solid #1E293B",
        flex_shrink="0",
        z_index="45",
    )


def mobile_nav_drawer(context: str = "shop") -> rx.Component:
    """Zero-dependency slide-over mobile navigation drawer (< 1024px)."""
    return rx.cond(
        InventoryState.mobile_nav_open,
        rx.box(
            # Translucent Backdrop
            rx.box(
                position="fixed",
                inset="0",
                background="rgba(7, 11, 20, 0.72)",
                backdrop_filter="blur(4px)",
                z_index="70",
                on_click=InventoryState.close_mobile_nav,
            ),
            # Left Slide-Out Panel
            rx.box(
                _sidebar_inner_content(context=context, is_drawer=True),
                position="fixed",
                top="0",
                left="0",
                width="min(275px, 84vw)",
                height="100dvh",
                padding="18px 14px",
                background="#0F1624",
                border_right="1px solid #24314A",
                box_shadow="12px 0 36px rgba(0, 0, 0, 0.65)",
                z_index="75",
            ),
            display=rx.breakpoints(initial="block", lg="none"),
        ),
        rx.fragment(),
    )


def pagination_bar(
    current_page: rx.Var[int],
    total_pages: rx.Var[int],
    on_prev,
    on_next,
) -> rx.Component:
    """Nexoria-styled responsive pagination controls for grids and tables."""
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
            padding_x="14px",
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
        spacing="2",
        wrap="wrap",
        width="100%",
        padding_y="12px",
    )
