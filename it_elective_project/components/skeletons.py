"""Reusable Nexoria-themed Skeleton Loading Placeholders (Zero External Dependencies)."""

import reflex as rx


def kpi_tile_skeleton() -> rx.Component:
    """Skeleton placeholder matching _kpi_tile exact height and structure."""
    return rx.box(
        rx.hstack(
            rx.vstack(
                rx.skeleton(width="74px", height="12px", loading=True),
                rx.skeleton(width="112px", height="26px", loading=True),
                rx.skeleton(width="136px", height="12px", loading=True),
                spacing="2",
                align="start",
            ),
            rx.spacer(),
            rx.skeleton(width="42px", height="42px", loading=True, style={"borderRadius": "12px"}),
            width="100%",
            align="center",
        ),
        padding="16px",
        border_radius="14px",
        background="#151D2E",
        border="1px solid #24314A",
    )


def kpi_grid_skeleton() -> rx.Component:
    """4-column responsive KPI grid skeleton."""
    return rx.grid(
        kpi_tile_skeleton(),
        kpi_tile_skeleton(),
        kpi_tile_skeleton(),
        kpi_tile_skeleton(),
        columns=rx.breakpoints(initial="1", sm="2", lg="4"),
        spacing="3",
        width="100%",
    )


def product_card_skeleton() -> rx.Component:
    """Skeleton placeholder matching _nexoria_product_card exact 360px layout."""
    return rx.box(
        rx.vstack(
            rx.skeleton(width="100%", height="185px", loading=True),
            rx.vstack(
                rx.skeleton(width="78%", height="20px", loading=True),
                rx.skeleton(width="94%", height="14px", loading=True),
                rx.spacer(),
                rx.hstack(
                    rx.vstack(
                        rx.skeleton(width="92px", height="14px", loading=True),
                        rx.skeleton(width="116px", height="22px", loading=True),
                        spacing="1",
                        align="start",
                    ),
                    rx.spacer(),
                    rx.vstack(
                        rx.skeleton(width="44px", height="12px", loading=True),
                        rx.skeleton(width="54px", height="16px", loading=True),
                        spacing="1",
                        align="end",
                    ),
                    width="100%",
                    align="end",
                ),
                rx.skeleton(
                    width="100%",
                    height="36px",
                    loading=True,
                    style={"borderRadius": "8px"},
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
    )


def product_grid_skeleton(count: int = 6) -> rx.Component:
    """Responsive grid of Nexoria product card skeletons."""
    return rx.grid(
        *[product_card_skeleton() for _ in range(count)],
        columns=rx.breakpoints(initial="1", sm="2", lg="2", xl="3"),
        spacing="4",
        width="100%",
    )


def order_card_skeleton() -> rx.Component:
    """Skeleton placeholder matching _user_order_card layout."""
    return rx.box(
        rx.flex(
            rx.vstack(
                rx.hstack(
                    rx.skeleton(width="110px", height="18px", loading=True),
                    rx.skeleton(
                        width="76px",
                        height="20px",
                        loading=True,
                        style={"borderRadius": "999px"},
                    ),
                    rx.skeleton(width="120px", height="18px", loading=True),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                ),
                rx.skeleton(width="82%", height="16px", loading=True),
                rx.skeleton(width="58%", height="14px", loading=True),
                spacing="2",
                align="start",
                flex="1",
                min_width="0",
            ),
            rx.vstack(
                rx.skeleton(width="56px", height="12px", loading=True),
                rx.skeleton(width="94px", height="22px", loading=True),
                rx.skeleton(width="88px", height="24px", loading=True),
                spacing="2",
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


def orders_feed_skeleton(count: int = 3) -> rx.Component:
    """Vertical list of shopper order card skeletons."""
    return rx.vstack(
        *[order_card_skeleton() for _ in range(count)],
        spacing="3",
        width="100%",
    )


def _inventory_row_skeleton() -> rx.Component:
    return rx.table.row(
        rx.table.cell(
            rx.hstack(
                rx.skeleton(
                    width="44px",
                    height="44px",
                    loading=True,
                    style={"borderRadius": "10px"},
                ),
                rx.vstack(
                    rx.skeleton(width="130px", height="15px", loading=True),
                    rx.skeleton(width="76px", height="12px", loading=True),
                    spacing="1",
                ),
                spacing="3",
                align="center",
            )
        ),
        rx.table.cell(rx.skeleton(width="74px", height="22px", loading=True)),
        rx.table.cell(rx.skeleton(width="78px", height="16px", loading=True)),
        rx.table.cell(
            rx.vstack(
                rx.skeleton(width="124px", height="24px", loading=True),
                rx.skeleton(width="96px", height="11px", loading=True),
                spacing="1",
            )
        ),
        rx.table.cell(
            rx.skeleton(width="96px", height="24px", loading=True, style={"borderRadius": "999px"})
        ),
        rx.table.cell(
            rx.skeleton(width="60px", height="20px", loading=True, style={"borderRadius": "999px"})
        ),
        rx.table.cell(
            rx.hstack(
                rx.skeleton(width="54px", height="24px", loading=True),
                rx.skeleton(width="68px", height="24px", loading=True),
                rx.skeleton(width="26px", height="24px", loading=True),
                spacing="2",
            )
        ),
        align="center",
    )


def inventory_table_skeleton(rows: int = 6) -> rx.Component:
    """Skeleton table matching Admin Inventory and Archive tables."""
    return rx.box(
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
            rx.table.body(*[_inventory_row_skeleton() for _ in range(rows)]),
            width="100%",
            min_width="760px",
        ),
        width="100%",
        overflow_x="auto",
    )


def cart_item_skeleton() -> rx.Component:
    """Skeleton placeholder matching _cart_line_item exact card height and spacing."""
    return rx.box(
        rx.hstack(
            rx.skeleton(
                width="48px",
                height="48px",
                loading=True,
                style={"borderRadius": "10px", "flexShrink": "0"},
            ),
            rx.vstack(
                rx.hstack(
                    rx.skeleton(width="132px", height="14px", loading=True),
                    rx.spacer(),
                    rx.skeleton(width="16px", height="16px", loading=True),
                    width="100%",
                    align="center",
                ),
                rx.hstack(
                    rx.skeleton(width="68px", height="15px", loading=True),
                    rx.spacer(),
                    rx.hstack(
                        rx.skeleton(width="22px", height="22px", loading=True),
                        rx.skeleton(width="20px", height="16px", loading=True),
                        rx.skeleton(width="22px", height="22px", loading=True),
                        spacing="1",
                        align="center",
                    ),
                    width="100%",
                    align="center",
                ),
                spacing="2",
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


def cart_panel_skeleton(count: int = 3) -> rx.Component:
    """Vertical list of cart item skeletons shown while fetching saved DB cart."""
    return rx.vstack(
        *[cart_item_skeleton() for _ in range(count)],
        spacing="2",
        width="100%",
    )


def _active_cart_row_skeleton() -> rx.Component:
    return rx.table.row(
        rx.table.cell(
            rx.vstack(
                rx.skeleton(width="115px", height="14px", loading=True),
                rx.skeleton(width="150px", height="11px", loading=True),
                rx.skeleton(width="124px", height="11px", loading=True),
                spacing="1",
            )
        ),
        rx.table.cell(rx.skeleton(width="210px", height="15px", loading=True)),
        rx.table.cell(rx.skeleton(width="58px", height="16px", loading=True)),
        rx.table.cell(rx.skeleton(width="76px", height="16px", loading=True)),
        rx.table.cell(
            rx.skeleton(width="94px", height="22px", loading=True, style={"borderRadius": "999px"})
        ),
        rx.table.cell(rx.skeleton(width="106px", height="12px", loading=True)),
        align="center",
    )


def active_carts_table_skeleton(rows: int = 4) -> rx.Component:
    """Skeleton table matching Admin Active Carts table."""
    return rx.box(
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
            rx.table.body(*[_active_cart_row_skeleton() for _ in range(rows)]),
            width="100%",
            min_width="780px",
        ),
        width="100%",
        overflow_x="auto",
    )


def _admin_order_row_skeleton() -> rx.Component:
    return rx.table.row(
        rx.table.cell(
            rx.vstack(
                rx.skeleton(width="96px", height="15px", loading=True),
                rx.skeleton(width="112px", height="11px", loading=True),
                spacing="1",
            )
        ),
        rx.table.cell(
            rx.vstack(
                rx.skeleton(width="110px", height="14px", loading=True),
                rx.skeleton(width="140px", height="11px", loading=True),
                rx.skeleton(width="126px", height="11px", loading=True),
                spacing="1",
            )
        ),
        rx.table.cell(
            rx.vstack(
                rx.skeleton(width="180px", height="14px", loading=True),
                rx.skeleton(width="110px", height="18px", loading=True),
                spacing="1",
            )
        ),
        rx.table.cell(rx.skeleton(width="80px", height="16px", loading=True)),
        rx.table.cell(
            rx.skeleton(width="82px", height="24px", loading=True, style={"borderRadius": "999px"})
        ),
        rx.table.cell(
            rx.hstack(
                rx.skeleton(width="68px", height="24px", loading=True),
                rx.skeleton(width="62px", height="24px", loading=True),
                rx.skeleton(width="26px", height="24px", loading=True),
                spacing="2",
            )
        ),
        align="center",
    )


def admin_orders_table_skeleton(rows: int = 5) -> rx.Component:
    """Skeleton table matching Admin Orders table."""
    return rx.box(
        rx.table.root(
            rx.table.header(
                rx.table.row(
                    rx.table.column_header_cell("Order & Time"),
                    rx.table.column_header_cell("Customer"),
                    rx.table.column_header_cell("Items"),
                    rx.table.column_header_cell("Total"),
                    rx.table.column_header_cell("Status"),
                    rx.table.column_header_cell("Actions"),
                )
            ),
            rx.table.body(*[_admin_order_row_skeleton() for _ in range(rows)]),
            width="100%",
            min_width="820px",
        ),
        width="100%",
        overflow_x="auto",
    )


def cart_item_skeleton() -> rx.Component:
    """Skeleton placeholder matching _cart_line_item exact card height and spacing."""
    return rx.box(
        rx.hstack(
            rx.skeleton(
                width="48px",
                height="48px",
                loading=True,
                style={"borderRadius": "10px", "flexShrink": "0"},
            ),
            rx.vstack(
                rx.hstack(
                    rx.skeleton(width="132px", height="14px", loading=True),
                    rx.spacer(),
                    rx.skeleton(width="16px", height="16px", loading=True),
                    width="100%",
                    align="center",
                ),
                rx.hstack(
                    rx.skeleton(width="68px", height="15px", loading=True),
                    rx.spacer(),
                    rx.hstack(
                        rx.skeleton(width="22px", height="22px", loading=True),
                        rx.skeleton(width="20px", height="16px", loading=True),
                        rx.skeleton(width="22px", height="22px", loading=True),
                        spacing="1",
                        align="center",
                    ),
                    width="100%",
                    align="center",
                ),
                spacing="2",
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


def cart_panel_skeleton(count: int = 3) -> rx.Component:
    """Vertical list of cart item skeletons shown while fetching saved DB cart."""
    return rx.vstack(
        *[cart_item_skeleton() for _ in range(count)],
        spacing="2",
        width="100%",
    )


def _active_cart_row_skeleton() -> rx.Component:
    return rx.table.row(
        rx.table.cell(
            rx.vstack(
                rx.skeleton(width="115px", height="14px", loading=True),
                rx.skeleton(width="150px", height="11px", loading=True),
                rx.skeleton(width="124px", height="11px", loading=True),
                spacing="1",
            )
        ),
        rx.table.cell(rx.skeleton(width="210px", height="15px", loading=True)),
        rx.table.cell(rx.skeleton(width="58px", height="16px", loading=True)),
        rx.table.cell(rx.skeleton(width="76px", height="16px", loading=True)),
        rx.table.cell(
            rx.skeleton(width="94px", height="22px", loading=True, style={"borderRadius": "999px"})
        ),
        rx.table.cell(rx.skeleton(width="106px", height="12px", loading=True)),
        align="center",
    )


def active_carts_table_skeleton(rows: int = 4) -> rx.Component:
    """Skeleton table matching Admin Active Carts table."""
    return rx.box(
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
            rx.table.body(*[_active_cart_row_skeleton() for _ in range(rows)]),
            width="100%",
            min_width="780px",
        ),
        width="100%",
        overflow_x="auto",
    )



def _chart_card_skeleton() -> rx.Component:
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.vstack(
                    rx.skeleton(width="150px", height="16px", loading=True),
                    rx.skeleton(width="210px", height="12px", loading=True),
                    spacing="1",
                    align="start",
                ),
                rx.spacer(),
                rx.skeleton(
                    width="68px",
                    height="22px",
                    loading=True,
                    style={"borderRadius": "999px"},
                ),
                width="100%",
                align="center",
            ),
            rx.skeleton(
                width="100%",
                height="240px",
                loading=True,
                style={"borderRadius": "10px"},
            ),
            spacing="3",
            width="100%",
        ),
        padding="16px",
        border_radius="14px",
        background="#151D2E",
        border="1px solid #24314A",
        width="100%",
    )


def analytics_charts_skeleton() -> rx.Component:
    """2x2 responsive skeleton grid matching Admin Analytics Recharts cards."""
    return rx.grid(
        _chart_card_skeleton(),
        _chart_card_skeleton(),
        _chart_card_skeleton(),
        _chart_card_skeleton(),
        columns=rx.breakpoints(initial="1", lg="2"),
        spacing="4",
        width="100%",
    )
