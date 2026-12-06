"""Type-annotated data models for the Nexoria Inventory & Order System."""

from typing import TypedDict


class UserRecord(TypedDict):
    """Authenticated user profile record."""

    id: str
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    delivery_location: str
    payment_method: str
    onboarding_completed: bool
    created_at: str


class SessionRecord(TypedDict):
    """Active session token record."""

    token: str
    user_id: str
    username: str
    full_name: str
    role: str
    expires_at: str
    created_at: str


class InventoryItem(TypedDict):
    """Inventory item record with image and dynamic stock status tagging."""

    id: int
    sku: str
    name: str
    category: str
    description: str
    image_url: str
    price: float
    price_fmt: str
    original_price_fmt: str
    stock: int
    low_stock_threshold: int
    over_stock_threshold: int
    is_active: bool
    is_trashed: bool
    status_label: str
    stock_tag: str
    stock_color: str
    created_at: str
    updated_at: str


class CartItem(TypedDict):
    """Shopping cart line item with thumbnail image and live cost calculation."""

    item_id: int
    sku: str
    name: str
    category: str
    image_url: str
    unit_price: float
    unit_price_fmt: str
    quantity: int
    max_stock: int
    subtotal: float
    subtotal_fmt: str


class OrderItemRecord(TypedDict):
    """Order line item."""

    id: int
    order_id: int
    item_id: int
    item_name: str
    sku: str
    unit_price: float
    unit_price_fmt: str
    quantity: int
    subtotal: float
    subtotal_fmt: str


class OrderRecord(TypedDict):
    """Customer order record with formatted metadata and item breakdown."""

    id: int
    order_number: str
    user_id: str
    customer_name: str
    customer_email: str
    total_items: int
    total_amount: float
    total_amount_fmt: str
    status: str
    status_color: str
    delivery_location: str
    payment_method: str
    notes: str
    created_at: str
    created_at_fmt: str
    created_at_ago: str
    is_new_order: bool
    is_trashed: bool
    items_summary: str


class ActiveCartSummary(TypedDict):
    """Summary of a shopper's active cart (added to cart, not yet checked out) for Admin view."""

    user_id: str
    username: str
    full_name: str
    email: str
    delivery_location: str
    total_items: int
    total_amount: float
    total_amount_fmt: str
    items_summary: str
    updated_at_fmt: str
