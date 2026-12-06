"""Strict Route Security Guards in Nexoria Midnight Navy Theme."""

import reflex as rx

from it_elective_project.state.auth_state import AuthState


def _security_gate_fallback() -> rx.Component:
    return rx.center(
        rx.box(
            rx.vstack(
                rx.box(
                    rx.icon("lock", size=32, color="#818CF8"),
                    padding="14px",
                    border_radius="999px",
                    background="rgba(99, 102, 241, 0.16)",
                ),
                rx.heading("Protected Area", size="5", weight="bold", color="white"),
                rx.hstack(
                    rx.link(
                        rx.button(
                            "Log In",
                            style={
                                "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                "color": "white",
                                "cursor": "pointer",
                            },
                        ),
                        href="/login",
                        underline="none",
                    ),
                    rx.cond(
                        AuthState.is_authenticated,
                        rx.cond(
                            AuthState.is_admin,
                            rx.link(
                                rx.button(
                                    "Go to Admin",
                                    variant="soft",
                                    color_scheme="jade",
                                ),
                                href="/admin",
                                underline="none",
                            ),
                            rx.link(
                                rx.button(
                                    "Go to Store",
                                    variant="soft",
                                    color_scheme="jade",
                                ),
                                href="/shop",
                                underline="none",
                            ),
                        ),
                        rx.fragment(),
                    ),
                    spacing="3",
                    padding_top="6px",
                ),
                spacing="3",
                align="center",
                padding="28px",
            ),
            background="#151D2E",
            border="1px solid #24314A",
            border_radius="18px",
            max_width="360px",
            width="100%",
        ),
        min_height="100dvh",
        padding="16px",
        background="#0B0F1A",
    )


def _session_loading_screen() -> rx.Component:
    """Minimal loading screen shown briefly while session token is verified."""
    return rx.center(
        rx.vstack(
            rx.box(
                rx.icon("hexagon", size=26, color="white"),
                padding="12px",
                border_radius="16px",
                background="linear-gradient(135deg, #6366F1 0%, #10B981 100%)",
                box_shadow="0 6px 24px rgba(99, 102, 241, 0.35)",
            ),
            rx.spinner(size="3", color="#818CF8"),
            spacing="4",
            align="center",
        ),
        min_height="100dvh",
        width="100%",
        padding="16px",
        background="#0B0F1A",
    )


def admin_route_guard(protected_content: rx.Component) -> rx.Component:
    return rx.cond(
        ~AuthState.auth_resolved | AuthState.is_checking_session,
        _session_loading_screen(),
        rx.cond(
            AuthState.is_authenticated & AuthState.is_admin,
            protected_content,
            _security_gate_fallback(),
        ),
    )


def authenticated_route_guard(protected_content: rx.Component) -> rx.Component:
    return rx.cond(
        ~AuthState.auth_resolved | AuthState.is_checking_session,
        _session_loading_screen(),
        rx.cond(
            AuthState.is_authenticated & AuthState.is_regular_user,
            protected_content,
            _security_gate_fallback(),
        ),
    )
