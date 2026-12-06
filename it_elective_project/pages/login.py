"""Nexoria Login, User Registration, and PIN-Protected Admin Sign-Up Pages."""

import reflex as rx

from it_elective_project.components.navbar import nexoria_brand_logo
from it_elective_project.state.auth_state import AuthState


def _login_form() -> rx.Component:
    return rx.form(
        rx.vstack(
            rx.vstack(
                rx.text("Username or Email", size="2", weight="medium", color="#E2E8F0"),
                rx.input(
                    name="login_identifier",
                    placeholder="Username or email",
                    value=AuthState.login_identifier,
                    on_change=AuthState.set_login_identifier,
                    size="3",
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.vstack(
                rx.text("Password", size="2", weight="medium", color="#E2E8F0"),
                rx.input(
                    rx.input.slot(
                        rx.icon_button(
                            rx.icon(rx.cond(AuthState.show_login_password, "eye-off", "eye"), size=15),
                            type="button",
                            size="1",
                            variant="ghost",
                            color_scheme="gray",
                            on_click=AuthState.toggle_login_password,
                            cursor="pointer",
                        ),
                        side="right",
                    ),
                    name="login_password",
                    type=rx.cond(AuthState.show_login_password, "text", "password"),
                    placeholder="Password",
                    value=AuthState.login_password,
                    on_change=AuthState.set_login_password,
                    size="3",
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.button(
                "Log In",
                type="submit",
                size="3",
                width="100%",
                style={
                    "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                    "color": "white",
                    "fontWeight": "bold",
                    "cursor": "pointer",
                },
                loading=AuthState.is_submitting,
            ),
            spacing="4",
            width="100%",
        ),
        on_submit=AuthState.handle_login,
        width="100%",
    )


def _register_form() -> rx.Component:
    """User sign-up form with strict input format hints, validation, and Enter-key submission."""
    return rx.form(
        rx.vstack(
            rx.vstack(
                rx.hstack(
                    rx.text("Username *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("3–20 chars, letters/numbers/_", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    name="reg_username",
                    placeholder="e.g. juan_delacruz",
                    value=AuthState.reg_username,
                    on_change=AuthState.set_reg_username,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Full Name *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("Letters & spaces only", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    name="reg_full_name",
                    placeholder="e.g. Juan Dela Cruz",
                    value=AuthState.reg_full_name,
                    on_change=AuthState.set_reg_full_name,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Email *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("Valid email required", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    name="reg_email",
                    type="email",
                    placeholder="you@example.com",
                    value=AuthState.reg_email,
                    on_change=AuthState.set_reg_email,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Password *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("Min 6 chars (letters + numbers)", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    rx.input.slot(
                        rx.icon_button(
                            rx.icon(rx.cond(AuthState.show_reg_password, "eye-off", "eye"), size=14),
                            type="button",
                            size="1",
                            variant="ghost",
                            color_scheme="gray",
                            on_click=AuthState.toggle_reg_password,
                            cursor="pointer",
                        ),
                        side="right",
                    ),
                    name="reg_password",
                    type=rx.cond(AuthState.show_reg_password, "text", "password"),
                    placeholder="Min 6 chars with letters & numbers",
                    value=AuthState.reg_password,
                    on_change=AuthState.set_reg_password,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.button(
                "Sign Up",
                type="submit",
                size="3",
                width="100%",
                style={
                    "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                    "color": "white",
                    "fontWeight": "bold",
                    "cursor": "pointer",
                },
                loading=AuthState.is_submitting,
            ),
            spacing="3",
            width="100%",
        ),
        on_submit=AuthState.handle_register,
        width="100%",
    )


def _login_video_ad_column() -> rx.Component:
    """Left column: Nexoria Store video advertising showcase with live deal overlay and pause/play control."""
    return rx.box(
        rx.script(
            """
            window.toggleLoginPromoVideo = function() {
                var vid = document.getElementById('nexoria-login-ad-video');
                var label = document.getElementById('nexoria-login-ad-btn-label');
                if (!vid) return;
                vid.disablePictureInPicture = true;
                if (vid.paused) {
                    vid.play().catch(function(){});
                    if (label) label.textContent = 'Pause Ad';
                } else {
                    vid.pause();
                    if (label) label.textContent = 'Play Ad';
                }
            };
            """
        ),
        # Background Advertising Video
        rx.el.video(
            rx.el.source(
                src="https://media.w3.org/2010/05/sintel/trailer.mp4",
                type="video/mp4",
            ),
            id="nexoria-login-ad-video",
            poster="https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=1200&q=80",
            auto_play=True,
            muted=True,
            loop=True,
            plays_inline=True,
            preload="auto",
            custom_attrs={
                "disablePictureInPicture": "true",
                "controlsList": "nodownload nofullscreen noremoteplayback",
            },
            style={
                "position": "absolute",
                "inset": "0",
                "width": "100%",
                "height": "100%",
                "objectFit": "cover",
                "display": "block",
                "background": "#070B14",
            },
        ),
        # Gradient & Content Overlay
        rx.box(
            rx.vstack(
                # Top Bar: Brand + Live Ad Badge + Pause/Play Control
                rx.hstack(
                    rx.hstack(
                        rx.box(
                            rx.text("FEATURED SHOWCASE", size="1", weight="bold", color="white"),
                            padding_x="10px",
                            padding_y="4px",
                            border_radius="999px",
                            background="linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                        ),
                        rx.box(
                            rx.text("11.11 FLASH DEALS", size="1", weight="bold", color="#070B14"),
                            padding_x="10px",
                            padding_y="4px",
                            border_radius="999px",
                            background="#34D399",
                        ),
                        spacing="2",
                        align="center",
                        wrap="wrap",
                    ),
                    rx.spacer(),
                    rx.el.button(
                        rx.hstack(
                            rx.icon("play", size=14, color="white"),
                            rx.el.span("Pause Ad", id="nexoria-login-ad-btn-label"),
                            spacing="2",
                            align="center",
                        ),
                        on_click=rx.call_script("window.toggleLoginPromoVideo()"),
                        style={
                            "padding": "6px 12px",
                            "borderRadius": "999px",
                            "background": "rgba(15, 22, 36, 0.82)",
                            "color": "white",
                            "border": "1px solid rgba(148, 163, 184, 0.28)",
                            "fontSize": "12px",
                            "fontWeight": "bold",
                            "cursor": "pointer",
                            "backdropFilter": "blur(6px)",
                            "flexShrink": "0",
                        },
                    ),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="2",
                ),
                rx.spacer(),
                # Bottom Marketing Headline + Featured Product Deal Card
                rx.vstack(
                    rx.heading(
                        "Shop Next-Gen Creator Gear & Tech in Real Time.",
                        size=rx.breakpoints(initial="5", sm="6", md="7"),
                        weight="bold",
                        color="white",
                        line_height="1.15",
                    ),
                    rx.text(
                        "Discover exclusive Nexoria Store flash deals with live stock tracking, instant cart totals, and seamless checkout.",
                        size="2",
                        color="rgba(226, 232, 240, 0.88)",
                    ),
                    # Featured Product Showcase Pill Card inside the Video Ad
                    rx.box(
                        rx.hstack(
                            rx.image(
                                src="https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=400&q=80",
                                width="52px",
                                height="52px",
                                border_radius="12px",
                                object_fit="cover",
                                flex_shrink="0",
                            ),
                            rx.vstack(
                                rx.hstack(
                                    rx.text(
                                        "Featured in Video",
                                        size="1",
                                        weight="bold",
                                        color="#34D399",
                                    ),
                                    rx.badge("Up to 50% OFF", color_scheme="indigo", size="1"),
                                    spacing="2",
                                    align="center",
                                    wrap="wrap",
                                ),
                                rx.text(
                                    "UltraBook Pro 14 M3 & Creator Studio Peripherals",
                                    size="2",
                                    weight="bold",
                                    color="white",
                                ),
                                spacing="0",
                                align="start",
                                min_width="0",
                            ),
                            spacing="3",
                            align="center",
                            width="100%",
                        ),
                        padding="12px 14px",
                        border_radius="14px",
                        background="rgba(21, 29, 46, 0.90)",
                        border="1px solid rgba(52, 211, 153, 0.35)",
                        backdrop_filter="blur(10px)",
                        width="100%",
                    ),
                    spacing="3",
                    align="start",
                    width="100%",
                ),
                min_height=rx.breakpoints(initial="260px", sm="300px", md="560px"),
                height="100%",
                width="100%",
                padding=rx.breakpoints(initial="18px", sm="22px", md="28px"),
                justify="between",
                spacing="4",
            ),
            position="relative",
            width="100%",
            height="100%",
            background="linear-gradient(180deg, rgba(11, 15, 26, 0.48) 0%, rgba(11, 15, 26, 0.25) 40%, rgba(11, 15, 26, 0.95) 100%)",
        ),
        position="relative",
        width="100%",
        min_height=rx.breakpoints(initial="260px", sm="300px", md="560px"),
        height="100%",
        overflow="hidden",
        background="#0B0F1A",
    )


def _login_auth_column() -> rx.Component:
    """Right column: Nexoria Login / Sign Up form and PIN-protected Admin Sign-Up link."""
    return rx.center(
        rx.vstack(
            rx.center(
                nexoria_brand_logo("6"),
                width="100%",
                padding_bottom="2px",
            ),
            rx.text(
                "Sign in to shop flash deals or manage warehouse inventory",
                size="2",
                color="#94A3B8",
                text_align="center",
                width="100%",
            ),
            rx.grid(
                rx.button(
                    "Log In",
                    variant=rx.cond(AuthState.auth_tab == "login", "solid", "soft"),
                    color_scheme="indigo",
                    on_click=AuthState.set_auth_tab("login"),
                    width="100%",
                    cursor="pointer",
                ),
                rx.button(
                    "Sign Up",
                    variant=rx.cond(AuthState.auth_tab == "register", "solid", "soft"),
                    color_scheme="indigo",
                    on_click=AuthState.set_auth_tab("register"),
                    width="100%",
                    cursor="pointer",
                ),
                columns="2",
                spacing="2",
                width="100%",
            ),
            rx.cond(
                AuthState.auth_error != "",
                rx.callout(
                    AuthState.auth_error,
                    icon="triangle-alert",
                    color_scheme="red",
                    size="1",
                    width="100%",
                ),
                rx.fragment(),
            ),
            rx.cond(
                AuthState.auth_tab == "login",
                _login_form(),
                _register_form(),
            ),
            rx.divider(border_color="#24314A"),
            rx.center(
                rx.link(
                    rx.hstack(
                        rx.icon("key-round", size=13, color="#34D399"),
                        rx.text(
                            "Admin Sign Up (PIN Protected)",
                            size="1",
                            weight="medium",
                            color="#94A3B8",
                        ),
                        spacing="1",
                        align="center",
                    ),
                    href="/admin-signup",
                    underline="none",
                ),
                width="100%",
                padding_top="2px",
            ),
            spacing="4",
            width="100%",
            max_width="380px",
        ),
        width="100%",
        height="100%",
        padding=rx.breakpoints(initial="20px", sm="28px", md="32px"),
        background="#151D2E",
    )


def login_page() -> rx.Component:
    """2-Column Nexoria Auth Screen: Left Video Advertising Showcase + Right Login/Sign Up Form."""
    return rx.center(
        rx.box(
            rx.grid(
                _login_video_ad_column(),
                _login_auth_column(),
                columns=rx.breakpoints(initial="1", md="2"),
                spacing="0",
                width="100%",
            ),
            background="#151D2E",
            border="1px solid #24314A",
            border_radius=rx.breakpoints(initial="18px", md="24px"),
            box_shadow="0 24px 64px rgba(0, 0, 0, 0.72)",
            width="100%",
            max_width="980px",
            overflow="hidden",
        ),
        min_height="100dvh",
        padding=rx.breakpoints(initial="12px", sm="20px"),
        background="radial-gradient(circle at top, #1A2342 0%, #0B0F1A 65%)",
    )


def _admin_pin_gate_card() -> rx.Component:
    """PIN Gate requiring 12345 before the Admin Sign Up page can be viewed (Enter supported)."""
    return rx.form(
        rx.vstack(
            rx.center(
                rx.box(
                    rx.icon("key-round", size=28, color="#818CF8"),
                    padding="14px",
                    border_radius="999px",
                    background="rgba(99, 102, 241, 0.16)",
                ),
                width="100%",
            ),
            rx.heading(
                "Enter Admin PIN",
                size="5",
                weight="bold",
                color="white",
                text_align="center",
            ),
            rx.cond(
                AuthState.admin_pin_error != "",
                rx.callout(
                    AuthState.admin_pin_error,
                    icon="triangle-alert",
                    color_scheme="red",
                    size="1",
                    width="100%",
                ),
                rx.fragment(),
            ),
            rx.input(
                name="admin_pin_input",
                type="password",
                placeholder="Enter PIN",
                value=AuthState.admin_pin_input,
                on_change=AuthState.set_admin_pin_input,
                size="3",
                width="100%",
                text_align="center",
            ),
            rx.button(
                "Unlock Admin Sign Up",
                type="submit",
                size="3",
                width="100%",
                style={
                    "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                    "color": "white",
                    "fontWeight": "bold",
                    "cursor": "pointer",
                },
            ),
            rx.center(
                rx.link(
                    rx.text("Back to Login", size="2", color="#94A3B8"),
                    href="/login",
                    underline="none",
                ),
                width="100%",
                padding_top="4px",
            ),
            spacing="4",
            width="100%",
        ),
        on_submit=AuthState.verify_admin_pin,
        width="100%",
    )


def _admin_create_signup_form() -> rx.Component:
    """Admin registration form visible only after PIN 12345 is verified (Enter supported)."""
    return rx.form(
        rx.vstack(
            rx.center(
                nexoria_brand_logo("5", show_store_badge=False),
                width="100%",
            ),
            rx.heading(
                "Admin Create Sign Up",
                size="5",
                weight="bold",
                color="white",
                text_align="center",
            ),
            rx.cond(
                AuthState.auth_error != "",
                rx.callout(
                    AuthState.auth_error,
                    icon="triangle-alert",
                    color_scheme="red",
                    size="1",
                    width="100%",
                ),
                rx.fragment(),
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Admin Username *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("3–20 chars, letters/numbers/_", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    name="admin_reg_username",
                    placeholder="e.g. admin_manager",
                    value=AuthState.admin_reg_username,
                    on_change=AuthState.set_admin_reg_username,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Full Name *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("Letters & spaces only", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    name="admin_reg_full_name",
                    placeholder="Administrator Name",
                    value=AuthState.admin_reg_full_name,
                    on_change=AuthState.set_admin_reg_full_name,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Email *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("Valid email required", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    name="admin_reg_email",
                    type="email",
                    placeholder="admin@example.com",
                    value=AuthState.admin_reg_email,
                    on_change=AuthState.set_admin_reg_email,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.vstack(
                rx.hstack(
                    rx.text("Password *", size="2", weight="medium", color="#E2E8F0"),
                    rx.spacer(),
                    rx.text("Min 6 chars (letters + numbers)", size="1", color="#64748B"),
                    width="100%",
                    align="center",
                    wrap="wrap",
                    spacing="1",
                ),
                rx.input(
                    rx.input.slot(
                        rx.icon_button(
                            rx.icon(
                                rx.cond(AuthState.show_admin_reg_password, "eye-off", "eye"),
                                size=14,
                            ),
                            type="button",
                            size="1",
                            variant="ghost",
                            color_scheme="gray",
                            on_click=AuthState.toggle_admin_reg_password,
                            cursor="pointer",
                        ),
                        side="right",
                    ),
                    name="admin_reg_password",
                    type=rx.cond(AuthState.show_admin_reg_password, "text", "password"),
                    placeholder="Min 6 chars with letters & numbers",
                    value=AuthState.admin_reg_password,
                    on_change=AuthState.set_admin_reg_password,
                    width="100%",
                ),
                spacing="1",
                width="100%",
            ),
            rx.button(
                "Create Admin Account",
                type="submit",
                size="3",
                width="100%",
                style={
                    "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                    "color": "white",
                    "fontWeight": "bold",
                    "cursor": "pointer",
                },
                loading=AuthState.is_submitting,
            ),
            rx.center(
                rx.link(
                    rx.text("Back to Login", size="2", color="#94A3B8"),
                    href="/login",
                    underline="none",
                ),
                width="100%",
                padding_top="4px",
            ),
            spacing="3",
            width="100%",
        ),
        on_submit=AuthState.handle_admin_register,
        width="100%",
    )


def admin_signup_page() -> rx.Component:
    """Dedicated /admin-signup page gated by PIN 12345."""
    return rx.center(
        rx.box(
            rx.cond(
                AuthState.admin_pin_unlocked,
                _admin_create_signup_form(),
                _admin_pin_gate_card(),
            ),
            padding=rx.breakpoints(initial="22px", sm="32px"),
            background="#151D2E",
            border="1px solid #24314A",
            border_radius="20px",
            box_shadow="0 20px 50px rgba(0, 0, 0, 0.65)",
            width="100%",
            max_width="410px",
        ),
        min_height="100dvh",
        padding=rx.breakpoints(initial="12px", sm="20px"),
        background="radial-gradient(circle at top, #1A2342 0%, #0B0F1A 65%)",
    )
