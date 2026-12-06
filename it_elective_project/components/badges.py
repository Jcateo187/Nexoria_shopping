"""Dynamic Stock Tag Badges, Order Status Badges, and Category Badges."""

import reflex as rx

from it_elective_project.models import InventoryItem, OrderRecord


def stock_status_badge(item: InventoryItem) -> rx.Component:
    """Render dynamic color-coded badge for Out of Stock, Low Stock, Optimal Stock, or Over-Stock."""
    return rx.match(
        item["stock_tag"],
        (
            "Out of Stock",
            rx.badge(
                rx.hstack(
                    rx.icon("circle-x", size=13),
                    rx.text("Out of Stock"),
                    spacing="1",
                    align="center",
                ),
                color_scheme="red",
                variant="solid",
                radius="full",
                size="2",
            ),
        ),
        (
            "Low Stock",
            rx.badge(
                rx.hstack(
                    rx.icon("triangle-alert", size=13),
                    rx.text("Low Stock"),
                    spacing="1",
                    align="center",
                ),
                color_scheme="amber",
                variant="soft",
                radius="full",
                size="2",
            ),
        ),
        (
            "Over-Stock",
            rx.badge(
                rx.hstack(
                    rx.icon("layers", size=13),
                    rx.text("Over-Stock"),
                    spacing="1",
                    align="center",
                ),
                color_scheme="purple",
                variant="soft",
                radius="full",
                size="2",
            ),
        ),
        rx.badge(
            rx.hstack(
                rx.icon("circle-check", size=13),
                rx.text("Optimal Stock"),
                spacing="1",
                align="center",
            ),
            color_scheme="teal",
            variant="soft",
            radius="full",
            size="2",
        ),
    )


def item_active_badge(item: InventoryItem) -> rx.Component:
    """Render Active, Archived, or Trashed visibility badge."""
    return rx.cond(
        item["is_trashed"],
        rx.badge("Trashed", color_scheme="red", variant="surface", radius="full", size="1"),
        rx.cond(
            item["is_active"],
            rx.badge("Active", color_scheme="green", variant="surface", radius="full", size="1"),
            rx.badge("Archived", color_scheme="gray", variant="surface", radius="full", size="1"),
        ),
    )


def category_badge(category: rx.Var[str] | str) -> rx.Component:
    """Render category pill badge."""
    return rx.badge(
        category,
        color_scheme="indigo",
        variant="surface",
        radius="medium",
        size="1",
    )


def order_status_badge(order: OrderRecord) -> rx.Component:
    """Render color-coded order fulfillment status badge."""
    return rx.match(
        order["status"],
        (
            "Pending",
            rx.badge(
                rx.hstack(rx.icon("clock", size=12), rx.text("Pending"), spacing="1", align="center"),
                color_scheme="amber",
                variant="soft",
                radius="full",
                size="2",
            ),
        ),
        (
            "Processing",
            rx.badge(
                rx.hstack(rx.icon("loader", size=12), rx.text("Processing"), spacing="1", align="center"),
                color_scheme="blue",
                variant="soft",
                radius="full",
                size="2",
            ),
        ),
        (
            "Completed",
            rx.badge(
                rx.hstack(rx.icon("check-check", size=12), rx.text("Completed"), spacing="1", align="center"),
                color_scheme="green",
                variant="soft",
                radius="full",
                size="2",
            ),
        ),
        (
            "Cancelled",
            rx.badge(
                rx.hstack(rx.icon("ban", size=12), rx.text("Cancelled"), spacing="1", align="center"),
                color_scheme="red",
                variant="soft",
                radius="full",
                size="2",
            ),
        ),
        rx.badge(order["status"], color_scheme="gray", variant="soft", radius="full", size="2"),
    )
