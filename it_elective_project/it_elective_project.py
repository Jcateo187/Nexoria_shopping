"""Main Reflex Application Entry Point & Route Configuration."""

import reflex as rx

from it_elective_project.pages.admin_dashboard import admin_dashboard_page
from it_elective_project.pages.login import admin_signup_page, login_page
from it_elective_project.pages.user_shop import user_shop_page
from it_elective_project.state.auth_state import AuthState
from it_elective_project.state.cart_state import CartState
from it_elective_project.state.inventory_state import InventoryState

app = rx.App()

app.add_page(
    login_page,
    route="/",
    title="Nexoria | Log In",
    on_load=AuthState.guard_login_page,
)
app.add_page(
    login_page,
    route="/login",
    title="Nexoria | Log In",
    on_load=AuthState.guard_login_page,
)
app.add_page(
    admin_signup_page,
    route="/admin-signup",
    title="Nexoria | Admin Sign Up",
    on_load=AuthState.reset_admin_signup_gate,
)

app.add_page(
    admin_dashboard_page,
    route="/admin",
    title="Nexoria Admin | Inventory & Orders",
    on_load=[
        AuthState.guard_admin_route,
        InventoryState.load_inventory_and_orders,
        InventoryState.start_realtime_sync,
    ],
)

app.add_page(
    user_shop_page,
    route="/shop",
    title="Nexoria Store",
    on_load=[
        AuthState.guard_user_route,
        InventoryState.load_inventory_and_orders,
        CartState.load_user_orders,
        InventoryState.start_realtime_sync,
    ],
)
