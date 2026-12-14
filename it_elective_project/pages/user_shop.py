"""Nexoria Storefront: Sticky Search & Tabs, Marketing Promo Carousel, Endless 5-Row Scroll & Clickable Cards."""

import reflex as rx

from it_elective_project.components.badges import order_status_badge
from it_elective_project.components.guards import authenticated_route_guard
from it_elective_project.components.navbar import (
    mobile_nav_drawer,
    mobile_top_navbar,
    nexoria_sidebar,
    pagination_bar,
)
from it_elective_project.components.skeletons import (
    cart_panel_skeleton,
    orders_feed_skeleton,
    product_grid_skeleton,
)
from it_elective_project.models import CartItem, InventoryItem, OrderRecord
from it_elective_project.state.auth_state import AuthState
from it_elective_project.state.cart_state import CartState
from it_elective_project.state.inventory_state import CATEGORIES, InventoryState

INFINITE_SCROLL_SCRIPT = """
(function() {
    var PAUSE_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/></svg>';
    var PLAY_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="6 3 20 12 6 21 6 3"/></svg>';

    window.detectUserBrowserLocation = function() {
        return new Promise(function(resolve) {
            if (!navigator.geolocation) {
                resolve('ERR|Geolocation is not supported by your browser.');
                return;
            }
            var allowed = window.confirm('Nexoria Store would like permission to access your current GPS location to auto-fill your Delivery Address. Allow location access?');
            if (!allowed) {
                resolve('ERR|Location permission was cancelled by user.');
                return;
            }
            navigator.geolocation.getCurrentPosition(
                function(pos) {
                    var lat = pos.coords.latitude.toFixed(5);
                    var lon = pos.coords.longitude.toFixed(5);
                    fetch('https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=' + lat + '&lon=' + lon)
                        .then(function(r) { return r.json(); })
                        .then(function(data) {
                            if (data && data.display_name) {
                                resolve('OK|' + data.display_name);
                            } else {
                                resolve('OK|Verified GPS Address (' + lat + ', ' + lon + ')');
                            }
                        })
                        .catch(function() {
                            resolve('OK|Verified GPS Address (' + lat + ', ' + lon + ')');
                        });
                },
                function(err) {
                    if (err && err.code === 1) {
                        resolve('ERR|Browser location permission denied. Please allow location access in your browser settings.');
                    } else {
                        resolve('ERR|Unable to retrieve your current location. Please type your address manually.');
                    }
                },
                { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
            );
        });
    };

    window.toggleNexoriaPromoVideo = function(videoId, btnId) {
        var vid = document.getElementById(videoId);
        var btn = document.getElementById(btnId);
        if (!vid) return;
        vid.disablePictureInPicture = true;
        if (vid.paused) {
            vid.dataset.userPaused = 'false';
            vid.play().catch(function(){});
            if (btn) {
                btn.innerHTML = PAUSE_SVG;
                btn.style.background = '#6366F1';
                btn.style.color = '#FFFFFF';
            }
        } else {
            vid.dataset.userPaused = 'true';
            vid.pause();
            if (btn) {
                btn.innerHTML = PLAY_SVG;
                btn.style.background = '#34D399';
                btn.style.color = '#070B14';
            }
        }
    };

    if (window._nexoriaEndlessTimer) {
        clearInterval(window._nexoriaEndlessTimer);
    }
    window._nexoriaEndlessTimer = setInterval(function() {
        var container = document.getElementById('nexoria-shop-scroll-container');
        if (!container) return;
        var contRect = container.getBoundingClientRect();

        // 1. Endless scroll check at 5 rows
        var sentinel = document.getElementById('nexoria-endless-sentinel');
        if (sentinel) {
            var rect = sentinel.getBoundingClientRect();
            if (rect.top <= contRect.bottom + 120) {
                var btn = document.getElementById('nexoria-load-more-trigger');
                if (btn && !btn.disabled) {
                    btn.click();
                }
            }
        }

        // 2. Auto-play promo videos when visible, disable PiP, and ensure icon-only button
        var pairs = [
            ['nexoria-promo-video-1', 'nexoria-pause-btn-1'],
            ['nexoria-promo-video-2', 'nexoria-pause-btn-2'],
            ['nexoria-modal-promo-video', 'nexoria-modal-pause-btn']
        ];
        for (var i = 0; i < pairs.length; i++) {
            var vid = document.getElementById(pairs[i][0]);
            var pBtn = document.getElementById(pairs[i][1]);
            if (!vid) continue;
            vid.disablePictureInPicture = true;
            vid.setAttribute('disablePictureInPicture', '');
            vid.setAttribute('controlsList', 'nodownload nofullscreen noremoteplayback');
            if (pairs[i][0] === 'nexoria-modal-promo-video') {
                if (vid.dataset.userPaused !== 'true' && vid.paused) {
                    vid.play().catch(function(){});
                    if (pBtn) pBtn.innerHTML = PAUSE_SVG;
                }
                continue;
            }
            var vRect = vid.getBoundingClientRect();
            var isVisible = (vRect.top < contRect.bottom - 50) && (vRect.bottom > contRect.top + 80);
            if (isVisible) {
                if (vid.dataset.userPaused !== 'true' && vid.paused) {
                    vid.play().catch(function(){});
                }
                if (pBtn && !vid.paused && pBtn.innerHTML.indexOf('<svg') === -1) {
                    pBtn.innerHTML = PAUSE_SVG;
                }
            } else {
                if (!vid.paused) {
                    vid.pause();
                }
            }
        }
    }, 350);

    if (window._nexoriaCarouselTimer) {
        clearInterval(window._nexoriaCarouselTimer);
    }
    window._nexoriaCarouselTimer = setInterval(function() {
        var nextBtn = document.getElementById('nexoria-promo-next-btn');
        if (nextBtn) {
            nextBtn.click();
        }
    }, 5000);

    // Enter-key shortcuts for textarea onboarding modal & open product detail modal
    if (!window._nexoriaEnterKeyBound) {
        window._nexoriaEnterKeyBound = true;
        document.addEventListener('keydown', function(e) {
            if (e.key !== 'Enter') return;
            var active = document.activeElement;
            if (active && active.id === 'nexoria-onboarding-location-input' && !e.shiftKey) {
                e.preventDefault();
                var saveBtn = document.getElementById('nexoria-onboarding-submit-btn');
                if (saveBtn && !saveBtn.disabled) saveBtn.click();
                return;
            }
            var addBtn = document.getElementById('nexoria-modal-add-to-cart-btn');
            if (addBtn && !addBtn.disabled) {
                var tag = active ? active.tagName.toUpperCase() : '';
                if (tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'BUTTON' && tag !== 'A') {
                    e.preventDefault();
                    addBtn.click();
                }
            }
        });
    }
})();
"""


def _category_pill(cat: str) -> rx.Component:
    selected = InventoryState.selected_category == cat
    return rx.box(
        rx.text(
            cat,
            size="2",
            weight="bold",
            color=rx.cond(selected, "#070B14", "#E2E8F0"),
        ),
        padding_x="16px",
        padding_y="7px",
        border_radius="999px",
        background=rx.cond(selected, "#34D399", "#1B253A"),
        border=rx.cond(selected, "1px solid #34D399", "1px solid #2D3D5C"),
        cursor="pointer",
        on_click=InventoryState.set_selected_category(cat),
    )


def _promo_dot(idx: int) -> rx.Component:
    active = InventoryState.promo_slide_index == idx
    return rx.box(
        width=rx.cond(active, "24px", "8px"),
        height="8px",
        border_radius="999px",
        background=rx.cond(active, "#818CF8", "rgba(255, 255, 255, 0.35)"),
        cursor="pointer",
        transition="all 0.2s ease",
        on_click=InventoryState.set_promo_slide(idx),
    )


def _marketing_promo_carousel() -> rx.Component:
    """Responsive Nexoria Store Marketing Campaign Image Carousel (Sales, Promos, Vouchers)."""
    promo = InventoryState.current_promo
    return rx.box(
        # Background Hero Marketing Image
        rx.image(
            src=promo["image"],
            position="absolute",
            inset="0",
            width="100%",
            height="100%",
            object_fit="cover",
        ),
        # Gradient Overlay & Marketing Copy (grows cleanly on narrow mobile screens)
        rx.box(
            rx.hstack(
                rx.icon_button(
                    rx.icon("chevron-left", size=18),
                    size="2",
                    radius="full",
                    style={
                        "background": "rgba(15, 22, 36, 0.72)",
                        "color": "white",
                        "cursor": "pointer",
                        "flexShrink": "0",
                    },
                    on_click=InventoryState.prev_promo_slide,
                ),
                rx.vstack(
                    rx.hstack(
                        rx.box(
                            rx.text(promo["tag"], size="1", weight="bold", color="white"),
                            padding_x="10px",
                            padding_y="3px",
                            border_radius="999px",
                            background="linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                        ),
                        rx.box(
                            rx.text(promo["badge"], size="1", weight="bold", color="#070B14"),
                            padding_x="10px",
                            padding_y="3px",
                            border_radius="999px",
                            background="#34D399",
                        ),
                        spacing="2",
                        align="center",
                        wrap="wrap",
                    ),
                    rx.heading(
                        promo["title"],
                        size=rx.breakpoints(initial="4", sm="5", md="6"),
                        weight="bold",
                        color="white",
                        line_height="1.2",
                    ),
                    rx.text(
                        promo["subtitle"],
                        size=rx.breakpoints(initial="1", sm="2"),
                        color="rgba(226, 232, 240, 0.90)",
                        max_width="540px",
                    ),
                    rx.hstack(
                        rx.button(
                            rx.icon("sparkles", size=15),
                            promo["cta"],
                            size="2",
                            radius="full",
                            style={
                                "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                "color": "white",
                                "fontWeight": "bold",
                                "cursor": "pointer",
                            },
                            on_click=InventoryState.apply_promo_category,
                        ),
                        rx.spacer(),
                        rx.hstack(
                            _promo_dot(0),
                            _promo_dot(1),
                            _promo_dot(2),
                            _promo_dot(3),
                            spacing="2",
                            align="center",
                        ),
                        width="100%",
                        align="center",
                        wrap="wrap",
                        spacing="2",
                        padding_top="4px",
                    ),
                    spacing="2",
                    align="start",
                    flex="1",
                    min_width="0",
                    padding_x=rx.breakpoints(initial="4px", sm="12px"),
                ),
                rx.icon_button(
                    rx.icon("chevron-right", size=18),
                    id="nexoria-promo-next-btn",
                    size="2",
                    radius="full",
                    style={
                        "background": "rgba(15, 22, 36, 0.72)",
                        "color": "white",
                        "cursor": "pointer",
                        "flexShrink": "0",
                    },
                    on_click=InventoryState.next_promo_slide,
                ),
                width="100%",
                min_height=rx.breakpoints(initial="210px", sm="220px"),
                align="center",
                spacing="2",
                padding=rx.breakpoints(initial="12px", sm="18px", md="20px"),
            ),
            position="relative",
            width="100%",
            height="100%",
            background=promo["gradient"],
        ),
        position="relative",
        width="100%",
        min_height=rx.breakpoints(initial="210px", sm="220px"),
        border_radius="18px",
        overflow="hidden",
        border="1px solid #2D3D5C",
        box_shadow="0 12px 32px rgba(0, 0, 0, 0.45)",
    )


def _promo_video_card(
    video_id: str,
    btn_id: str,
    video_url: str,
    poster_url: str,
    product_name: str,
    product_price: str,
    original_price: str,
    product_sku: str,
    caption: str,
) -> rx.Component:
    """Single Nexoria Store Video Ad card (no PiP button, icon-only pause button, clickable to open video overlay)."""
    return rx.box(
        rx.vstack(
            rx.box(
                rx.el.video(
                    rx.el.source(src=video_url, type="video/mp4"),
                    id=video_id,
                    poster=poster_url,
                    muted=True,
                    loop=True,
                    plays_inline=True,
                    preload="auto",
                    custom_attrs={
                        "disablePictureInPicture": "true",
                        "controlsList": "nodownload nofullscreen noremoteplayback",
                    },
                    on_click=CartState.shop_promoted_product(product_sku, video_url),
                    style={
                        "width": "100%",
                        "height": "220px",
                        "objectFit": "cover",
                        "display": "block",
                        "background": "#070B14",
                        "cursor": "pointer",
                    },
                ),
                # Top-right Icon-Only Pause / Play Button (No text, no emoji)
                rx.el.button(
                    rx.icon("pause", size=16),
                    id=btn_id,
                    on_click=rx.call_script(
                        f"window.toggleNexoriaPromoVideo('{video_id}', '{btn_id}')"
                    ).stop_propagation,
                    style={
                        "position": "absolute",
                        "top": "12px",
                        "right": "12px",
                        "width": "36px",
                        "height": "36px",
                        "padding": "0",
                        "display": "flex",
                        "alignItems": "center",
                        "justifyContent": "center",
                        "borderRadius": "999px",
                        "background": "#6366F1",
                        "color": "#FFFFFF",
                        "border": "none",
                        "cursor": "pointer",
                        "boxShadow": "0 4px 12px rgba(0,0,0,0.45)",
                        "zIndex": "5",
                    },
                ),
                position="relative",
                width="100%",
                height="220px",
                min_height="220px",
                overflow="hidden",
            ),
            # Promoted Product Footer Bar (Responsive on Mobile & Desktop)
            rx.flex(
                rx.vstack(
                    rx.hstack(
                        rx.text(
                            product_name,
                            weight="bold",
                            size="3",
                            color="white",
                            truncate=True,
                        ),
                        rx.text(product_price, weight="bold", size="3", color="#FBBF24"),
                        rx.text(
                            original_price,
                            size="2",
                            color="#64748B",
                            style={"textDecoration": "line-through"},
                        ),
                        spacing="2",
                        align="center",
                        wrap="wrap",
                        width="100%",
                    ),
                    rx.text(
                        caption,
                        size="1",
                        color="#94A3B8",
                        truncate=True,
                        width="100%",
                    ),
                    spacing="1",
                    align="start",
                    flex="1",
                    min_width="0",
                    width="100%",
                ),
                rx.button(
                    rx.icon("shopping-bag", size=14),
                    "View Deal",
                    size="2",
                    width=rx.breakpoints(initial="100%", sm="auto"),
                    style={
                        "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                        "color": "white",
                        "fontWeight": "bold",
                        "cursor": "pointer",
                        "flexShrink": "0",
                    },
                    on_click=CartState.shop_promoted_product(product_sku, video_url).stop_propagation,
                ),
                direction=rx.breakpoints(initial="column", sm="row"),
                width="100%",
                min_height="72px",
                align=rx.breakpoints(initial="stretch", sm="center"),
                padding="12px 14px",
                gap="3",
                on_click=CartState.shop_promoted_product(product_sku, video_url),
            ),
            spacing="0",
            width="100%",
            height="100%",
        ),
        background="#151D2E",
        border="1px solid #2D3D5C",
        border_radius="16px",
        height="auto",
        overflow="hidden",
        cursor="pointer",
        box_shadow="0 8px 24px rgba(0, 0, 0, 0.35)",
    )


def _product_promo_videos_section() -> rx.Component:
    """2 Featured Product Promo Videos that auto-play when seen and include icon-only Pause/Play controls."""
    return rx.grid(
        _promo_video_card(
            video_id="nexoria-promo-video-1",
            btn_id="nexoria-pause-btn-1",
            video_url="https://media.w3.org/2010/05/sintel/trailer.mp4",
            poster_url="https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=800&q=80",
            product_name="UltraBook Pro 14 M3",
            product_price="₱1,299.00",
            original_price="₱1,753.65",
            product_sku="ELC-1001",
            caption="M3 Pro performance & all-day battery — Click View Deal to shop!",
        ),
        _promo_video_card(
            video_id="nexoria-promo-video-2",
            btn_id="nexoria-pause-btn-2",
            video_url="https://media.w3.org/2010/05/bunny/trailer.mp4",
            poster_url="https://images.unsplash.com/photo-1551645120-d70bfe84c826?auto=format&fit=crop&w=800&q=80",
            product_name="LG UltraGear 27\" 240Hz OLED",
            product_price="₱42,990.00",
            original_price="₱58,036.50",
            product_sku="PER-2005",
            caption="240Hz 0.03ms OLED esports gaming display — Limited Flash Deal!",
        ),
        columns=rx.breakpoints(initial="1", lg="2"),
        spacing="4",
        width="100%",
    )


def _user_onboarding_modal() -> rx.Component:
    """New User Onboarding Dialog: Delivery Location Input & COD Payment Setup (Enter supported)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.form(
                rx.vstack(
                    rx.hstack(
                        rx.box(
                            rx.icon("map-pin", size=20, color="white"),
                            padding="10px",
                            border_radius="12px",
                            background="linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                        ),
                        rx.vstack(
                            rx.dialog.title(
                                "Nexoria Store Delivery & Payment Setup",
                                margin="0",
                                size="4",
                                color="white",
                            ),
                            rx.text(
                                "Complete your shipping location & payment method to start shopping",
                                size="1",
                                color="#94A3B8",
                            ),
                            spacing="0",
                            align="start",
                        ),
                        spacing="3",
                        align="center",
                        width="100%",
                    ),
                    rx.cond(
                        AuthState.onboarding_error != "",
                        rx.callout(
                            AuthState.onboarding_error,
                            icon="triangle-alert",
                            color_scheme="red",
                            size="1",
                            width="100%",
                        ),
                        rx.fragment(),
                    ),
                    rx.vstack(
                        rx.hstack(
                            rx.icon("navigation", size=14, color="#34D399"),
                            rx.text(
                                "Delivery Location / Full Shipping Address *",
                                size="2",
                                weight="bold",
                                color="white",
                            ),
                            rx.spacer(),
                            rx.button(
                                rx.icon("locate-fixed", size=14),
                                "Use Location",
                                type="button",
                                size="1",
                                variant="soft",
                                color_scheme="jade",
                                loading=AuthState.is_detecting_location,
                                on_click=AuthState.request_browser_location,
                                cursor="pointer",
                            ),
                            spacing="2",
                            align="center",
                            width="100%",
                        ),
                        rx.text_area(
                            id="nexoria-onboarding-location-input",
                            name="onboarding_location_input",
                            placeholder="House/Unit No., Street, Barangay, City, Province...",
                            value=AuthState.onboarding_location_input,
                            on_change=AuthState.set_onboarding_location_input,
                            rows="3",
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.hstack(
                            rx.icon("wallet", size=14, color="#818CF8"),
                            rx.text(
                                "Payment Method *",
                                size="2",
                                weight="bold",
                                color="white",
                            ),
                            rx.spacer(),
                            rx.badge("COD ONLY", color_scheme="indigo", variant="solid", size="1"),
                            spacing="2",
                            align="center",
                            width="100%",
                        ),
                        rx.box(
                            rx.hstack(
                                rx.box(
                                    rx.icon("banknote", size=20, color="#070B14"),
                                    padding="8px",
                                    border_radius="10px",
                                    background="#34D399",
                                ),
                                rx.vstack(
                                    rx.hstack(
                                        rx.text(
                                            "Cash on Delivery (COD)",
                                            size="2",
                                            weight="bold",
                                            color="white",
                                        ),
                                        rx.badge("Active & Selected", color_scheme="teal", size="1"),
                                        spacing="2",
                                        align="center",
                                    ),
                                    rx.text(
                                        "Pay in cash directly to the courier when your order arrives at your location.",
                                        size="1",
                                        color="#94A3B8",
                                    ),
                                    spacing="0",
                                    align="start",
                                ),
                                rx.spacer(),
                                rx.icon("circle-check", size=20, color="#34D399"),
                                spacing="3",
                                align="center",
                                width="100%",
                            ),
                            padding="12px",
                            border_radius="12px",
                            background="rgba(52, 211, 153, 0.10)",
                            border="1px solid #34D399",
                            width="100%",
                        ),
                        spacing="2",
                        width="100%",
                    ),
                    rx.hstack(
                        rx.cond(
                            AuthState.current_delivery_location != "",
                            rx.dialog.close(
                                rx.button(
                                    "Cancel",
                                    type="button",
                                    variant="outline",
                                    color_scheme="gray",
                                    cursor="pointer",
                                ),
                            ),
                            rx.fragment(),
                        ),
                        rx.button(
                            rx.icon("check", size=16),
                            "Save Delivery & COD Setup",
                            id="nexoria-onboarding-submit-btn",
                            type="submit",
                            flex="1",
                            size="3",
                            loading=AuthState.is_saving_onboarding,
                            style={
                                "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                "color": "white",
                                "fontWeight": "bold",
                                "cursor": "pointer",
                            },
                        ),
                        spacing="3",
                        width="100%",
                        padding_top="6px",
                    ),
                    spacing="4",
                    width="100%",
                ),
                on_submit=AuthState.save_onboarding_profile,
                width="100%",
            ),
            max_width="460px",
            width="94vw",
            max_height="90dvh",
            overflow_y="auto",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=AuthState.show_onboarding_modal,
        on_open_change=AuthState.set_show_onboarding_modal,
    )


def _product_detail_modal() -> rx.Component:
    """Nexoria Store Product Detail Modal — plays live video inside the overlay when a video card is clicked."""
    p = CartState.selected_product
    out_of_stock = p["stock"] <= 0
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.box(
                    rx.cond(
                        CartState.selected_product_video_url != "",
                        rx.box(
                            rx.el.video(
                                rx.el.source(
                                    src=CartState.selected_product_video_url,
                                    type="video/mp4",
                                ),
                                id="nexoria-modal-promo-video",
                                poster=p["image_url"],
                                auto_play=True,
                                muted=True,
                                loop=True,
                                plays_inline=True,
                                custom_attrs={
                                    "disablePictureInPicture": "true",
                                    "controlsList": "nodownload nofullscreen noremoteplayback",
                                },
                                style={
                                    "width": "100%",
                                    "height": "250px",
                                    "objectFit": "cover",
                                    "borderRadius": "14px",
                                    "display": "block",
                                    "background": "#070B14",
                                },
                            ),
                            rx.el.button(
                                rx.icon("pause", size=16),
                                id="nexoria-modal-pause-btn",
                                on_click=rx.call_script(
                                    "window.toggleNexoriaPromoVideo('nexoria-modal-promo-video', 'nexoria-modal-pause-btn')"
                                ),
                                style={
                                    "position": "absolute",
                                    "top": "12px",
                                    "right": "12px",
                                    "width": "36px",
                                    "height": "36px",
                                    "padding": "0",
                                    "display": "flex",
                                    "alignItems": "center",
                                    "justifyContent": "center",
                                    "borderRadius": "999px",
                                    "background": "#6366F1",
                                    "color": "#FFFFFF",
                                    "border": "none",
                                    "cursor": "pointer",
                                    "boxShadow": "0 4px 12px rgba(0,0,0,0.45)",
                                    "zIndex": "5",
                                },
                            ),
                            position="relative",
                            width="100%",
                        ),
                        rx.image(
                            src=p["image_url"],
                            width="100%",
                            height="250px",
                            object_fit="cover",
                            border_radius="14px",
                        ),
                    ),
                    rx.box(
                        rx.text(p["category"], size="1", weight="bold", color="white"),
                        position="absolute",
                        top="12px",
                        left="12px",
                        padding_x="10px",
                        padding_y="4px",
                        border_radius="999px",
                        background="rgba(15, 22, 36, 0.84)",
                    ),
                    position="relative",
                    width="100%",
                ),
                rx.vstack(
                    rx.hstack(
                        rx.dialog.title(p["name"], margin="0", size="5", color="white"),
                        rx.spacer(),
                        rx.text(p["sku"], size="1", color="#34D399"),
                        width="100%",
                        align="center",
                    ),
                    rx.text(p["description"], size="2", color="#94A3B8"),
                    rx.divider(border_color="#24314A", margin_y="6px"),
                    rx.hstack(
                        rx.vstack(
                            rx.text("Deal Price", size="1", color="#64748B"),
                            rx.hstack(
                                rx.box(
                                    rx.text(p["price_fmt"], size="6", weight="bold", color="#FBBF24"),
                                    padding_x=rx.cond(
                                        InventoryState.price_changed_ids.contains(p["id"]),
                                        "6px",
                                        "0px",
                                    ),
                                    border_radius="6px",
                                    background=rx.cond(
                                        InventoryState.price_changed_ids.contains(p["id"]),
                                        "rgba(251, 191, 36, 0.18)",
                                        "transparent",
                                    ),
                                    transition="all 0.2s ease",
                                ),
                                rx.text(
                                    p["original_price_fmt"],
                                    size="3",
                                    color="#64748B",
                                    style={"textDecoration": "line-through"},
                                ),
                                spacing="2",
                                align="baseline",
                            ),
                            spacing="0",
                        ),
                        rx.spacer(),
                        rx.vstack(
                            rx.text("Available Stock", size="1", color="#64748B"),
                            rx.box(
                                rx.text(
                                    f"{p['stock']} units left",
                                    size="2",
                                    weight="bold",
                                    color="#34D399",
                                ),
                                padding_x=rx.cond(
                                    InventoryState.stock_changed_ids.contains(p["id"]),
                                    "6px",
                                    "0px",
                                ),
                                padding_y=rx.cond(
                                    InventoryState.stock_changed_ids.contains(p["id"]),
                                    "1px",
                                    "0px",
                                ),
                                border_radius="6px",
                                background=rx.cond(
                                    InventoryState.stock_changed_ids.contains(p["id"]),
                                    "rgba(52, 211, 153, 0.22)",
                                    "transparent",
                                ),
                                border=rx.cond(
                                    InventoryState.stock_changed_ids.contains(p["id"]),
                                    "1px solid rgba(52, 211, 153, 0.70)",
                                    "1px solid transparent",
                                ),
                                transition="all 0.2s ease",
                            ),
                            spacing="0",
                            align="end",
                        ),
                        width="100%",
                        align="center",
                    ),
                    rx.hstack(
                        rx.text("Quantity", size="2", weight="medium", color="white"),
                        rx.spacer(),
                        rx.hstack(
                            rx.icon_button(
                                rx.icon("minus", size=14),
                                size="2",
                                variant="soft",
                                color_scheme="gray",
                                on_click=CartState.decrement_detail_qty,
                                disabled=out_of_stock | (CartState.detail_quantity <= 1),
                                cursor="pointer",
                            ),
                            rx.text(
                                rx.cond(out_of_stock, 0, CartState.detail_quantity),
                                size="3",
                                weight="bold",
                                color="white",
                                min_width="32px",
                                text_align="center",
                            ),
                            rx.icon_button(
                                rx.icon("plus", size=14),
                                size="2",
                                variant="soft",
                                color_scheme="indigo",
                                on_click=CartState.increment_detail_qty,
                                disabled=out_of_stock | (CartState.detail_quantity >= p["stock"]),
                                cursor="pointer",
                            ),
                            spacing="2",
                            align="center",
                        ),
                        width="100%",
                        align="center",
                        padding_y="6px",
                    ),
                    rx.hstack(
                        rx.dialog.close(
                            rx.button(
                                "Close",
                                variant="outline",
                                color_scheme="gray",
                                size="3",
                                cursor="pointer",
                            ),
                        ),
                        rx.button(
                            rx.icon(rx.cond(out_of_stock, "ban", "shopping-bag"), size=16),
                            rx.cond(
                                out_of_stock,
                                "Out of Stock — Cannot Add to Cart",
                                f"Add to Cart ({CartState.detail_subtotal_fmt})",
                            ),
                            id="nexoria-modal-add-to-cart-btn",
                            size="3",
                            flex="1",
                            disabled=out_of_stock,
                            style=rx.cond(
                                out_of_stock,
                                {
                                    "background": "#1E293B",
                                    "color": "#64748B",
                                    "cursor": "not-allowed",
                                    "pointerEvents": "none",
                                    "opacity": "0.55",
                                },
                                {
                                    "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                    "color": "white",
                                    "fontWeight": "bold",
                                    "cursor": "pointer",
                                },
                            ),
                            on_click=CartState.add_selected_product_to_cart,
                        ),
                        spacing="3",
                        width="100%",
                        padding_top="6px",
                    ),
                    spacing="2",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="480px",
            width="94vw",
            max_height="90dvh",
            overflow_y="auto",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=CartState.show_product_modal,
        on_open_change=CartState.set_show_product_modal,
    )


def _nexoria_product_card(item: InventoryItem) -> rx.Component:
    """Clickable Nexoria Store product card with field-only live update highlights (never flashes whole card)."""
    out_of_stock = item["stock"] <= 0
    stock_changed = InventoryState.stock_changed_ids.contains(item["id"])
    price_changed = InventoryState.price_changed_ids.contains(item["id"])
    info_changed = InventoryState.info_changed_ids.contains(item["id"])
    return rx.box(
        rx.vstack(
            # Clickable Product Image Container (Fixed 185px height)
            rx.box(
                rx.image(
                    src=item["image_url"],
                    width="100%",
                    height="185px",
                    object_fit="cover",
                ),
                rx.box(
                    rx.text(item["category"], size="1", weight="bold", color="white"),
                    position="absolute",
                    bottom="10px",
                    right="10px",
                    padding_x="8px",
                    padding_y="2px",
                    border_radius="6px",
                    background="rgba(15, 22, 36, 0.80)",
                    backdrop_filter="blur(4px)",
                ),
                position="relative",
                width="100%",
                height="185px",
                min_height="185px",
                overflow="hidden",
                background="#0B0F1A",
                on_click=CartState.open_product_detail(item),
            ),
            # Clickable Product Details & Locked Bottom Add to Cart Button
            rx.vstack(
                rx.vstack(
                    rx.text(
                        item["name"],
                        weight="bold",
                        size="3",
                        color=rx.cond(info_changed, "#34D399", "white"),
                        width="100%",
                        style={
                            "whiteSpace": "nowrap",
                            "overflow": "hidden",
                            "textOverflow": "ellipsis",
                            "height": "22px",
                            "lineHeight": "22px",
                            "transition": "color 0.2s ease",
                        },
                    ),
                    rx.text(
                        item["description"],
                        size="1",
                        color="#94A3B8",
                        width="100%",
                        style={
                            "whiteSpace": "nowrap",
                            "overflow": "hidden",
                            "textOverflow": "ellipsis",
                            "height": "18px",
                            "lineHeight": "18px",
                        },
                    ),
                    spacing="1",
                    width="100%",
                    on_click=CartState.open_product_detail(item),
                ),
                rx.spacer(),
                rx.hstack(
                    rx.vstack(
                        rx.hstack(
                            rx.box(
                                rx.text("Flash Deal", size="1", weight="bold", color="#070B14"),
                                padding_x="6px",
                                padding_y="1px",
                                border_radius="4px",
                                background="#FBBF24",
                            ),
                            rx.text(item["sku"], size="1", color="#64748B"),
                            spacing="2",
                            align="center",
                        ),
                        rx.hstack(
                            rx.box(
                                rx.text(
                                    item["price_fmt"],
                                    size="5",
                                    weight="bold",
                                    color="#FBBF24",
                                ),
                                padding_x=rx.cond(price_changed, "6px", "0px"),
                                border_radius="6px",
                                background=rx.cond(
                                    price_changed, "rgba(251, 191, 36, 0.20)", "transparent"
                                ),
                                border=rx.cond(
                                    price_changed,
                                    "1px solid rgba(251, 191, 36, 0.70)",
                                    "1px solid transparent",
                                ),
                                transition="all 0.2s ease",
                            ),
                            rx.text(
                                item["original_price_fmt"],
                                size="2",
                                color="#64748B",
                                style={"textDecoration": "line-through"},
                            ),
                            spacing="2",
                            align="baseline",
                        ),
                        spacing="0",
                        align="start",
                    ),
                    rx.spacer(),
                    rx.vstack(
                        rx.text("In Stock", size="1", color="#64748B"),
                        rx.box(
                            rx.text(
                                f"{item['stock']} left",
                                size="2",
                                weight="bold",
                                color="#34D399",
                            ),
                            padding_x=rx.cond(stock_changed, "6px", "0px"),
                            padding_y=rx.cond(stock_changed, "1px", "0px"),
                            border_radius="6px",
                            background=rx.cond(
                                stock_changed, "rgba(52, 211, 153, 0.22)", "transparent"
                            ),
                            border=rx.cond(
                                stock_changed,
                                "1px solid rgba(52, 211, 153, 0.75)",
                                "1px solid transparent",
                            ),
                            transition="all 0.2s ease",
                        ),
                        spacing="0",
                        align="end",
                    ),
                    width="100%",
                    align="end",
                    on_click=CartState.open_product_detail(item),
                ),
                rx.button(
                    rx.icon(rx.cond(out_of_stock, "ban", "shopping-bag"), size=16),
                    rx.cond(out_of_stock, "Out of Stock", "Add to Cart"),
                    width="100%",
                    size="2",
                    disabled=out_of_stock,
                    style=rx.cond(
                        out_of_stock,
                        {
                            "background": "#1E293B",
                            "color": "#64748B",
                            "height": "36px",
                            "cursor": "not-allowed",
                            "pointerEvents": "none",
                            "opacity": "0.55",
                        },
                        {
                            "background": "linear-gradient(90deg, #6366F1 0%, #8B5CF6 100%)",
                            "color": "white",
                            "fontWeight": "bold",
                            "cursor": "pointer",
                            "height": "36px",
                        },
                    ),
                    on_click=CartState.add_to_cart(item).stop_propagation,
                ),
                padding="14px",
                spacing="2",
                width="100%",
                flex="1",
            ),
            spacing="0",
            width="100%",
            height="100%",
        ),
        background="#151D2E",
        border="1px solid #24314A",
        border_radius="16px",
        min_height="360px",
        height="100%",
        overflow="hidden",
        cursor="pointer",
        _hover={
            "border_color": "#6366F1",
            "transform": "translateY(-3px)",
            "box_shadow": "0 10px 24px rgba(99, 102, 241, 0.22)",
        },
        transition="all 0.16s ease",
    )


def _cart_line_item(c_item: CartItem) -> rx.Component:
    qty_changed = CartState.cart_qty_changed_ids.contains(c_item["item_id"])
    price_changed = CartState.cart_price_changed_ids.contains(
        c_item["item_id"]
    ) | InventoryState.price_changed_ids.contains(c_item["item_id"])
    return rx.box(
        rx.hstack(
            rx.image(
                src=c_item["image_url"],
                width="48px",
                height="48px",
                border_radius="10px",
                object_fit="cover",
            ),
            rx.vstack(
                rx.hstack(
                    rx.text(
                        c_item["name"],
                        weight="bold",
                        size="2",
                        color="white",
                        truncate=True,
                        max_width="175px",
                    ),
                    rx.spacer(),
                    rx.icon_button(
                        rx.icon("x", size=13),
                        size="1",
                        variant="ghost",
                        color_scheme="gray",
                        title="Remove item",
                        on_click=CartState.remove_from_cart(c_item["item_id"]),
                        cursor="pointer",
                    ),
                    width="100%",
                    align="center",
                ),
                rx.hstack(
                    rx.box(
                        rx.text(c_item["subtotal_fmt"], weight="bold", size="2", color="#FBBF24"),
                        padding_x=rx.cond(price_changed, "5px", "0px"),
                        border_radius="6px",
                        background=rx.cond(
                            price_changed, "rgba(251, 191, 36, 0.18)", "transparent"
                        ),
                        transition="all 0.2s ease",
                    ),
                    rx.spacer(),
                    rx.hstack(
                        rx.icon_button(
                            rx.icon("minus", size=11),
                            size="1",
                            variant="soft",
                            color_scheme="gray",
                            on_click=CartState.update_cart_quantity(c_item["item_id"], -1),
                            cursor="pointer",
                        ),
                        rx.box(
                            rx.text(
                                c_item["quantity"],
                                weight="bold",
                                size="2",
                                color=rx.cond(qty_changed, "#34D399", "white"),
                                min_width="20px",
                                text_align="center",
                            ),
                            padding_x="3px",
                            border_radius="6px",
                            background=rx.cond(
                                qty_changed, "rgba(52, 211, 153, 0.20)", "transparent"
                            ),
                            border=rx.cond(
                                qty_changed,
                                "1px solid rgba(52, 211, 153, 0.70)",
                                "1px solid transparent",
                            ),
                            transition="all 0.2s ease",
                        ),
                        rx.icon_button(
                            rx.icon("plus", size=11),
                            size="1",
                            variant="soft",
                            color_scheme="indigo",
                            on_click=CartState.update_cart_quantity(c_item["item_id"], 1),
                            cursor="pointer",
                        ),
                        spacing="1",
                        align="center",
                    ),
                    width="100%",
                    align="center",
                ),
                spacing="1",
                width="100%",
            ),
            spacing="3",
            align="center",
            width="100%",
        ),
        padding="10px",
        border_radius="12px",
        background="#1B253A",
        border="1px solid #2D3D5C",
        width="100%",
    )


def _cart_panel_inner(show_close_btn: bool = False) -> rx.Component:
    """Shared Nexoria Cart interior for both desktop docked right panel and mobile/tablet slide-over drawer."""
    return rx.vstack(
        rx.hstack(
            rx.icon("shopping-bag", size=20, color="#818CF8"),
            rx.text("Nexoria Cart", size="4", weight="bold", color="white"),
            rx.skeleton(
                rx.box(
                    rx.text(CartState.cart_total_items, size="1", weight="bold", color="#070B14"),
                    padding_x="8px",
                    padding_y="1px",
                    border_radius="999px",
                    background="#34D399",
                ),
                loading=CartState.show_cart_skeleton,
            ),
            rx.spacer(),
            rx.cond(
                ~CartState.show_cart_skeleton & ~CartState.is_cart_empty,
                rx.button(
                    "Clear",
                    size="1",
                    variant="ghost",
                    color_scheme="indigo",
                    on_click=CartState.clear_cart,
                    cursor="pointer",
                ),
                rx.fragment(),
            ),
            rx.cond(
                show_close_btn,
                rx.icon_button(
                    rx.icon("x", size=18),
                    size="2",
                    variant="ghost",
                    color_scheme="gray",
                    on_click=CartState.close_mobile_cart,
                    cursor="pointer",
                ),
                rx.fragment(),
            ),
            width="100%",
            align="center",
            padding_bottom="10px",
            border_bottom="1px solid #1E293B",
        ),
        rx.box(
            rx.cond(
                CartState.show_cart_skeleton,
                cart_panel_skeleton(3),
                rx.cond(
                    CartState.is_cart_empty,
                    rx.center(
                        rx.vstack(
                            rx.icon("shopping-cart", size=38, color="#334155"),
                            rx.text("Your bag is empty", size="2", weight="medium", color="#94A3B8"),
                            spacing="2",
                            align="center",
                            padding_y="60px",
                        ),
                        width="100%",
                    ),
                    rx.vstack(
                        rx.foreach(CartState.cart_items, _cart_line_item),
                        spacing="2",
                        width="100%",
                    ),
                ),
            ),
            flex="1",
            min_height="0",
            width="100%",
            overflow_y="auto",
            padding_y="8px",
        ),
        rx.box(
            rx.form(
                rx.vstack(
                    # Delivery Location Input (Synced with Onboarding Profile)
                    rx.vstack(
                        rx.hstack(
                            rx.icon("map-pin", size=13, color="#34D399"),
                            rx.text("Delivery Location *", size="1", weight="bold", color="white"),
                            rx.spacer(),
                            rx.button(
                                "Setup / Edit",
                                type="button",
                                size="1",
                                variant="ghost",
                                color_scheme="jade",
                                on_click=[CartState.close_mobile_cart, AuthState.open_onboarding_modal],
                                cursor="pointer",
                            ),
                            width="100%",
                            align="center",
                        ),
                        rx.hstack(
                            rx.input(
                                name="delivery_location",
                                placeholder="Enter shipping address or click location icon ->",
                                value=CartState.delivery_location,
                                on_change=CartState.set_delivery_location,
                                width="100%",
                                size="2",
                            ),
                            rx.icon_button(
                                rx.icon("locate-fixed", size=15),
                                type="button",
                                size="2",
                                variant="soft",
                                color_scheme="jade",
                                title="Detect my current location (Requires permission)",
                                loading=AuthState.is_detecting_location,
                                on_click=AuthState.request_browser_location,
                                cursor="pointer",
                            ),
                            spacing="2",
                            width="100%",
                            align="center",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    # Payment Method: Cash on Delivery (COD) Only
                    rx.box(
                        rx.hstack(
                            rx.icon("banknote", size=16, color="#34D399"),
                            rx.vstack(
                                rx.text("Payment Method", size="1", color="#94A3B8"),
                                rx.text(
                                    "Cash on Delivery (COD)",
                                    size="2",
                                    weight="bold",
                                    color="white",
                                ),
                                spacing="0",
                                align="start",
                            ),
                            rx.spacer(),
                            rx.badge("COD ONLY", color_scheme="teal", variant="soft", size="1"),
                            spacing="2",
                            align="center",
                            width="100%",
                        ),
                        padding="8px 10px",
                        border_radius="10px",
                        background="#1B253A",
                        border="1px solid rgba(52, 211, 153, 0.35)",
                        width="100%",
                    ),
                    rx.input(
                        name="checkout_notes",
                        placeholder="Add order note (optional)...",
                        value=CartState.checkout_notes,
                        on_change=CartState.set_checkout_notes,
                        width="100%",
                        size="2",
                    ),
                    rx.hstack(
                        rx.skeleton(
                            rx.text(
                                f"Total ({CartState.cart_total_items} items)",
                                size="2",
                                color="#94A3B8",
                            ),
                            loading=CartState.show_cart_skeleton,
                        ),
                        rx.spacer(),
                        rx.skeleton(
                            rx.text(
                                CartState.cart_grand_total_fmt,
                                size="5",
                                weight="bold",
                                color="#FBBF24",
                            ),
                            loading=CartState.show_cart_skeleton,
                        ),
                        width="100%",
                        align="center",
                    ),
                    rx.button(
                        rx.icon("zap", size=16),
                        "Place COD Order Now",
                        type="submit",
                        width="100%",
                        size="3",
                        disabled=CartState.show_cart_skeleton
                        | CartState.is_cart_empty
                        | CartState.is_checking_out,
                        loading=CartState.is_checking_out,
                        style=rx.cond(
                            CartState.show_cart_skeleton | CartState.is_cart_empty,
                            {
                                "background": "#1E293B",
                                "color": "#64748B",
                                "cursor": "not-allowed",
                            },
                            {
                                "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                "color": "white",
                                "fontWeight": "bold",
                                "cursor": "pointer",
                            },
                        ),
                    ),
                    spacing="2",
                    width="100%",
                ),
                on_submit=CartState.submit_checkout,
                width="100%",
            ),
            padding_top="10px",
            border_top="1px solid #1E293B",
            width="100%",
        ),
        width="100%",
        height="100%",
        spacing="0",
        overflow="hidden",
    )


def _nexoria_right_cart_panel() -> rx.Component:
    """Fixed Right Side Panel for Nexoria Cart on large desktop screens (1280px+)."""
    return rx.box(
        _cart_panel_inner(show_close_btn=False),
        display=rx.breakpoints(initial="none", xl="flex"),
        flex_direction="column",
        width="330px",
        min_width="330px",
        height="100dvh",
        padding="18px 16px",
        background="#0F1624",
        border_left="1px solid #1E293B",
        overflow="hidden",
        flex_shrink="0",
    )


def _mobile_cart_drawer() -> rx.Component:
    """Slide-over Right Cart Drawer for Mobile, Tablet & Medium Laptops (< 1280px)."""
    return rx.cond(
        CartState.mobile_cart_open,
        rx.box(
            rx.box(
                position="fixed",
                inset="0",
                background="rgba(7, 11, 20, 0.72)",
                backdrop_filter="blur(4px)",
                z_index="70",
                on_click=CartState.close_mobile_cart,
            ),
            rx.box(
                _cart_panel_inner(show_close_btn=True),
                position="fixed",
                top="0",
                right="0",
                width="min(360px, 92vw)",
                height="100dvh",
                padding="18px 16px",
                background="#0F1624",
                border_left="1px solid #24314A",
                box_shadow="-12px 0 36px rgba(0, 0, 0, 0.65)",
                z_index="75",
            ),
            display=rx.breakpoints(initial="block", xl="none"),
        ),
        rx.fragment(),
    )


SHOP_SORT_OPTIONS: list[str] = [
    "Featured",
    "Newest",
    "Oldest",
    "Price: Low to High",
    "Price: High to Low",
    "Stock: High to Low",
]

USER_ORDER_STATUS_FILTERS: list[str] = [
    "All",
    "Pending",
    "Processing",
    "Completed",
    "Cancelled",
]

USER_ORDER_SORT_OPTIONS: list[str] = [
    "Newest",
    "Oldest",
    "Highest Total",
    "Lowest Total",
]


def _order_receipt_modal() -> rx.Component:
    """Clean COD Order Confirmation & Receipt modal shown right after checkout or when clicking an order."""
    o = CartState.receipt_order
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.hstack(
                    rx.box(
                        rx.icon("circle-check", size=20, color="white"),
                        padding="10px",
                        border_radius="12px",
                        background="linear-gradient(135deg, #10B981 0%, #059669 100%)",
                    ),
                    rx.vstack(
                        rx.dialog.title("Order Receipt", margin="0", size="4", color="white"),
                        rx.hstack(
                            rx.text(o["order_number"], size="2", weight="bold", color="#34D399"),
                            rx.icon_button(
                                rx.icon("copy", size=12),
                                size="1",
                                variant="ghost",
                                color_scheme="gray",
                                title="Copy Order #",
                                on_click=[
                                    rx.set_clipboard(o["order_number"]),
                                    rx.toast.success("Order number copied"),
                                ],
                                cursor="pointer",
                            ),
                            rx.cond(
                                o["is_new_order"],
                                rx.badge("NEW", color_scheme="jade", variant="solid", size="1", radius="full"),
                                rx.fragment(),
                            ),
                            spacing="1",
                            align="center",
                        ),
                        rx.hstack(
                            rx.icon("clock", size=11, color="#64748B"),
                            rx.text(o["created_at_fmt"], size="1", color="#94A3B8"),
                            rx.cond(
                                o["created_at_ago"] != "",
                                rx.text(
                                    f"• {o['created_at_ago']}",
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
                        spacing="0",
                        align="start",
                    ),
                    rx.spacer(),
                    order_status_badge(o),
                    width="100%",
                    align="center",
                    spacing="3",
                ),
                rx.divider(border_color="#24314A"),
                rx.vstack(
                    rx.text("Items", size="1", weight="bold", color="#64748B"),
                    rx.text(o["items_summary"], size="2", color="white"),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
                rx.vstack(
                    rx.text("Delivery Address", size="1", weight="bold", color="#64748B"),
                    rx.hstack(
                        rx.icon("map-pin", size=14, color="#34D399"),
                        rx.text(o["delivery_location"], size="2", color="#34D399"),
                        spacing="1",
                        align="center",
                    ),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
                rx.divider(border_color="#24314A"),
                rx.hstack(
                    rx.badge(o["payment_method"], color_scheme="teal", variant="soft", size="2"),
                    rx.spacer(),
                    rx.vstack(
                        rx.text(f"Total ({o['total_items']} items)", size="1", color="#94A3B8"),
                        rx.text(o["total_amount_fmt"], size="5", weight="bold", color="#FBBF24"),
                        spacing="0",
                        align="end",
                    ),
                    width="100%",
                    align="center",
                ),
                rx.hstack(
                    rx.cond(
                        o["status"] == "Processing",
                        rx.button(
                            rx.icon("check-check", size=14),
                            "Order Received",
                            color_scheme="jade",
                            variant="soft",
                            loading=CartState.completing_order_id == o["id"],
                            on_click=CartState.confirm_order_received(o["id"]),
                            cursor="pointer",
                        ),
                        rx.fragment(),
                    ),
                    rx.spacer(),
                    rx.dialog.close(
                        rx.button(
                            "Close",
                            variant="outline",
                            color_scheme="gray",
                            cursor="pointer",
                        ),
                    ),
                    rx.button(
                        rx.icon("receipt", size=14),
                        "View My Orders",
                        style={
                            "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                            "color": "white",
                            "fontWeight": "bold",
                            "cursor": "pointer",
                        },
                        on_click=CartState.view_orders_from_receipt,
                    ),
                    align="center",
                    spacing="2",
                    wrap="wrap",
                    width="100%",
                    padding_top="6px",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="450px",
            width="94vw",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=CartState.show_receipt_modal,
        on_open_change=CartState.set_show_receipt_modal,
    )


def _shop_catalog_feed() -> rx.Component:
    """Sticky Search Bar + Category Tabs on top, Promo Carousel below, and Endless 5-Row Product Feed."""
    return rx.vstack(
        rx.script(INFINITE_SCROLL_SCRIPT),
        _product_detail_modal(),
        # STICKY TOP HEADER: Search Bar & Category Tabs ONLY (stays visible when user scrolls!)
        rx.box(
            rx.vstack(
                rx.flex(
                    rx.box(
                        rx.debounce_input(
                            rx.input(
                                rx.input.slot(rx.icon("search", size=16, color="#818CF8")),
                                rx.input.slot(
                                    rx.cond(
                                        InventoryState.search_query != "",
                                        rx.icon_button(
                                            rx.icon("x", size=14),
                                            size="1",
                                            variant="ghost",
                                            color_scheme="gray",
                                            title="Clear search",
                                            on_click=InventoryState.clear_search_query,
                                            cursor="pointer",
                                        ),
                                        rx.fragment(),
                                    ),
                                    side="right",
                                ),
                                placeholder="Search Nexoria Store products...",
                                value=InventoryState.search_query,
                                on_change=InventoryState.set_search_query,
                                width="100%",
                                radius="full",
                                size="3",
                            ),
                            debounce_timeout=250,
                            force_notify_by_enter=True,
                            force_notify_on_blur=True,
                        ),
                        width="100%",
                        max_width=rx.breakpoints(initial="100%", md="420px"),
                    ),
                    rx.hstack(
                        rx.select(
                            SHOP_SORT_OPTIONS,
                            value=InventoryState.shop_sort_by,
                            on_change=InventoryState.set_shop_sort_by,
                            size="2",
                        ),
                        rx.spacer(),
                        # Medium-laptop Cart Drawer trigger (1024px–1279px where sidebar is docked & cart is drawer)
                        rx.box(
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
                            display=rx.breakpoints(initial="none", lg="flex", xl="none"),
                            flex_shrink="0",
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
                    rx.foreach(CATEGORIES, _category_pill),
                    spacing="2",
                    wrap="wrap",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            position="sticky",
            top="0",
            z_index="40",
            width="100%",
            padding_x=rx.breakpoints(initial="14px", sm="18px", md="24px"),
            padding_top=rx.breakpoints(initial="12px", md="18px"),
            padding_bottom="14px",
            background="rgba(11, 15, 26, 0.94)",
            backdrop_filter="blur(14px)",
            border_bottom="1px solid #1E293B",
        ),
        # SCROLLING BODY: Marketing Carousel + 2 Auto-Play Product Promo Videos + Endless 5-Row Product Grid
        rx.vstack(
            # Marketing Strategy Image Carousel (Sales, Promo, Vouchers)
            _marketing_promo_carousel(),
            # 2 Auto-Play Product Promotional Videos with Pause/Play Button
            _product_promo_videos_section(),
            # Endless Product Cards Grid (Skeletons on initial load + 3 skeletons on Load More)
            rx.cond(
                InventoryState.show_initial_skeleton,
                product_grid_skeleton(6),
                rx.cond(
                    InventoryState.endless_shop_items.length() > 0,
                    rx.vstack(
                        rx.grid(
                            rx.foreach(InventoryState.endless_shop_items, _nexoria_product_card),
                            columns=rx.breakpoints(initial="1", sm="2", lg="2", xl="3"),
                            spacing="4",
                            width="100%",
                        ),
                        # Endless Scroll Sentinel & Scoped Batch Skeletons after every 5 rows
                        rx.box(
                            rx.vstack(
                                rx.cond(
                                    InventoryState.is_loading_more_shop,
                                    product_grid_skeleton(3),
                                    rx.box(height="12px"),
                                ),
                                rx.button(
                                    "Load More",
                                    id="nexoria-load-more-trigger",
                                    on_click=InventoryState.load_more_for_you_items,
                                    disabled=InventoryState.is_loading_more_shop,
                                    style={
                                        "opacity": "0",
                                        "height": "1px",
                                        "padding": "0",
                                        "pointerEvents": "none",
                                    },
                                ),
                                align="center",
                                spacing="1",
                                width="100%",
                            ),
                            id="nexoria-endless-sentinel",
                            width="100%",
                            padding_y="12px",
                        ),
                        spacing="4",
                        width="100%",
                    ),
                    rx.center(
                        rx.vstack(
                            rx.icon("package-x", size=40, color="#334155"),
                            rx.text("No products found", weight="bold", color="white"),
                            rx.button(
                                "View All",
                                size="2",
                                variant="soft",
                                color_scheme="indigo",
                                on_click=InventoryState.reset_filters,
                            ),
                            spacing="2",
                            align="center",
                            padding="48px",
                        ),
                        width="100%",
                    ),
                ),
            ),
            padding_x=rx.breakpoints(initial="14px", sm="18px", md="24px"),
            padding_top="16px",
            padding_bottom="32px",
            spacing="5",
            width="100%",
        ),
        spacing="0",
        width="100%",
    )


def _order_step_dot(label: str, reached: rx.Var[bool]) -> rx.Component:
    return rx.hstack(
        rx.box(
            width="8px",
            height="8px",
            border_radius="999px",
            background=rx.cond(reached, "#34D399", "#334155"),
        ),
        rx.text(
            label,
            size="1",
            weight=rx.cond(reached, "bold", "regular"),
            color=rx.cond(reached, "#E2E8F0", "#64748B"),
        ),
        spacing="1",
        align="center",
    )


def _order_progress_stepper(order: OrderRecord) -> rx.Component:
    """Clean 3-step visual COD fulfillment tracker (Placed -> Preparing -> Delivered)."""
    s = order["status"]
    step1 = True
    step2 = (s == "Processing") | (s == "Completed")
    step3 = s == "Completed"
    return rx.cond(
        s != "Cancelled",
        rx.hstack(
            _order_step_dot("Placed", step1),
            rx.box(
                width="20px",
                height="2px",
                background=rx.cond(step2, "#34D399", "#24314A"),
                border_radius="999px",
            ),
            _order_step_dot("Preparing", step2),
            rx.box(
                width="20px",
                height="2px",
                background=rx.cond(step3, "#34D399", "#24314A"),
                border_radius="999px",
            ),
            _order_step_dot("Delivered", step3),
            spacing="2",
            align="center",
            wrap="wrap",
            padding_top="4px",
        ),
        rx.fragment(),
    )


def _user_order_filter_pill(label: str) -> rx.Component:
    selected = CartState.user_order_status_filter == label
    return rx.button(
        label,
        size="1",
        radius="full",
        variant=rx.cond(selected, "solid", "soft"),
        color_scheme="indigo",
        on_click=CartState.set_user_order_status_filter(label),
        cursor="pointer",
    )


def _user_order_card(order: OrderRecord) -> rx.Component:
    is_cancelling_this = CartState.cancelling_order_id == order["id"]
    is_completing_this = CartState.completing_order_id == order["id"]
    is_order_busy = is_cancelling_this | is_completing_this
    status_changed = InventoryState.order_status_changed_ids.contains(order["id"])
    return rx.box(
        rx.flex(
            rx.vstack(
                rx.hstack(
                    rx.text(
                        order["order_number"],
                        weight="bold",
                        size="3",
                        color="#34D399",
                        cursor="pointer",
                        _hover={"text_decoration": "underline"},
                        on_click=CartState.open_order_receipt(order),
                    ),
                    rx.cond(
                        order["is_new_order"],
                        rx.badge("NEW", color_scheme="jade", variant="solid", size="1", radius="full"),
                        rx.fragment(),
                    ),
                    rx.skeleton(
                        rx.box(
                            order_status_badge(order),
                            display="inline-flex",
                            border_radius="999px",
                            box_shadow=rx.cond(
                                status_changed, "0 0 0 2px rgba(52, 211, 153, 0.75)", "none"
                            ),
                            transition="box-shadow 0.2s ease",
                        ),
                        loading=is_order_busy,
                    ),
                    rx.badge(
                        order["payment_method"],
                        color_scheme="teal",
                        variant="soft",
                        size="1",
                    ),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                ),
                rx.hstack(
                    rx.icon("clock", size=12, color="#64748B"),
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
                rx.text(order["items_summary"], size="2", color="white"),
                rx.hstack(
                    rx.icon("map-pin", size=13, color="#34D399"),
                    rx.text(
                        f"Deliver to: {order['delivery_location']}",
                        size="1",
                        weight="medium",
                        color="#34D399",
                    ),
                    spacing="1",
                    align="center",
                ),
                _order_progress_stepper(order),
                rx.cond(
                    order["notes"] != "",
                    rx.text(order["notes"], size="1", color="#94A3B8"),
                    rx.fragment(),
                ),
                spacing="1",
                align="start",
                flex="1",
                min_width="0",
            ),
            rx.vstack(
                rx.text(f"{order['total_items']} items", size="1", color="#94A3B8"),
                rx.text(order["total_amount_fmt"], size="4", weight="bold", color="#FBBF24"),
                rx.match(
                    order["status"],
                    (
                        "Pending",
                        rx.button(
                            rx.icon("ban", size=12),
                            "Cancel Order",
                            size="1",
                            variant="soft",
                            color_scheme="red",
                            loading=is_cancelling_this,
                            disabled=is_cancelling_this,
                            on_click=CartState.cancel_user_order(order["id"]),
                            cursor="pointer",
                        ),
                    ),
                    (
                        "Processing",
                        rx.vstack(
                            rx.badge(
                                rx.hstack(
                                    rx.icon("truck", size=11),
                                    rx.text("Preparing COD"),
                                    spacing="1",
                                    align="center",
                                ),
                                color_scheme="blue",
                                variant="soft",
                                size="1",
                            ),
                            rx.button(
                                rx.icon("check-check", size=12),
                                "Order Received",
                                size="1",
                                variant="solid",
                                color_scheme="jade",
                                loading=is_completing_this,
                                disabled=is_completing_this,
                                on_click=CartState.confirm_order_received(order["id"]),
                                cursor="pointer",
                            ),
                            spacing="1",
                            align=rx.breakpoints(initial="start", sm="end"),
                        ),
                    ),
                    (
                        "Completed",
                        rx.vstack(
                            rx.badge(
                                rx.hstack(
                                    rx.icon("shield-check", size=11),
                                    rx.text("Delivered"),
                                    spacing="1",
                                    align="center",
                                ),
                                color_scheme="green",
                                variant="soft",
                                size="1",
                            ),
                            rx.button(
                                rx.icon("rotate-ccw", size=12),
                                "Reorder",
                                size="1",
                                variant="soft",
                                color_scheme="jade",
                                on_click=CartState.reorder_from_past_order(order["id"]),
                                cursor="pointer",
                            ),
                            spacing="1",
                            align=rx.breakpoints(initial="start", sm="end"),
                        ),
                    ),
                    (
                        "Cancelled",
                        rx.button(
                            rx.icon("rotate-ccw", size=12),
                            "Reorder",
                            size="1",
                            variant="soft",
                            color_scheme="indigo",
                            on_click=CartState.reorder_from_past_order(order["id"]),
                            cursor="pointer",
                        ),
                    ),
                    rx.fragment(),
                ),
                spacing="1",
                align=rx.breakpoints(initial="start", sm="end"),
                flex_shrink="0",
            ),
            direction=rx.breakpoints(initial="column", sm="row"),
            justify="between",
            align=rx.breakpoints(initial="stretch", sm="center"),
            gap="3",
            width="100%",
        ),
        padding="16px",
        border_radius="14px",
        background="#151D2E",
        border="1px solid #24314A",
        width="100%",
    )


def _user_orders_feed() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.heading("My Orders", size="6", weight="bold", color="white"),
            rx.spacer(),
            rx.box(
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
                display=rx.breakpoints(initial="none", lg="flex", xl="none"),
            ),
            width="100%",
            align="center",
        ),
        rx.flex(
            rx.hstack(
                rx.foreach(USER_ORDER_STATUS_FILTERS, _user_order_filter_pill),
                spacing="2",
                wrap="wrap",
            ),
            rx.select(
                USER_ORDER_SORT_OPTIONS,
                value=CartState.user_order_sort_by,
                on_change=CartState.set_user_order_sort_by,
                size="2",
            ),
            direction=rx.breakpoints(initial="column", sm="row"),
            justify="between",
            align=rx.breakpoints(initial="stretch", sm="center"),
            gap="3",
            width="100%",
        ),
        rx.cond(
            CartState.show_orders_skeleton,
            orders_feed_skeleton(3),
            rx.cond(
                CartState.paginated_user_orders.length() > 0,
                rx.vstack(
                    rx.foreach(CartState.paginated_user_orders, _user_order_card),
                    pagination_bar(
                        CartState.user_order_page,
                        CartState.user_order_total_pages,
                        CartState.prev_user_order_page,
                        CartState.next_user_order_page,
                    ),
                    spacing="3",
                    width="100%",
                ),
                rx.center(
                    rx.vstack(
                        rx.icon("receipt", size=40, color="#334155"),
                        rx.text("No orders yet", weight="bold", color="white"),
                        spacing="2",
                        align="center",
                        padding="48px",
                    ),
                    width="100%",
                ),
            ),
        ),
        padding=rx.breakpoints(initial="14px", sm="20px", md="24px"),
        spacing="4",
        width="100%",
    )


def _user_shop_shell() -> rx.Component:
    """Responsive Nexoria Store shell: Mobile Header + Slide-Over Nav & Cart Drawers (<1280px) + Full 3-Column Desktop."""
    return rx.flex(
        rx.script(INFINITE_SCROLL_SCRIPT),
        mobile_top_navbar("shop"),
        mobile_nav_drawer("shop"),
        _mobile_cart_drawer(),
        nexoria_sidebar("shop"),
        _user_onboarding_modal(),
        _order_receipt_modal(),
        rx.box(
            rx.cond(
                CartState.shop_active_tab == "catalog",
                _shop_catalog_feed(),
                _user_orders_feed(),
            ),
            id="nexoria-shop-scroll-container",
            flex="1",
            min_width="0",
            min_height="0",
            width="100%",
            overflow_y="auto",
            background="#0B0F1A",
        ),
        _nexoria_right_cart_panel(),
        direction=rx.breakpoints(initial="column", lg="row"),
        width="100%",
        max_width="100vw",
        height="100dvh",
        overflow="hidden",
        background="#0B0F1A",
    )


def user_shop_page() -> rx.Component:
    return authenticated_route_guard(_user_shop_shell())
