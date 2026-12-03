"""Supabase PostgREST Service Layer.

Handles CRUD operations, Authentication, Session Token persistence/validation,
Inventory Management, and Atomic Order Checkout.
"""

from __future__ import annotations

import datetime
import hashlib
import re
import secrets
from typing import Any

import httpx

from it_elective_project.models import (
    CartItem,
    InventoryItem,
    OrderRecord,
    SessionRecord,
    UserRecord,
)

SUPABASE_URL = "https://cyohbyjgwoprzdhxvmyo.supabase.co"
REST_BASE_URL = f"{SUPABASE_URL}/rest/v1"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_nGDVBCQa4taTGxYqrzkfuQ_jISMJhDz"
PASSWORD_SALT = "it_elective_reflex_2026"

DEFAULT_CATEGORY_IMAGES: dict[str, str] = {
    "Electronics": "https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=600&q=80",
    "Peripherals": "https://images.unsplash.com/photo-1595225476474-87563907a212?auto=format&fit=crop&w=600&q=80",
    "Networking": "https://images.unsplash.com/photo-1544197150-b99a580bb7a8?auto=format&fit=crop&w=600&q=80",
    "Storage": "https://images.unsplash.com/photo-1597872200969-2b65d56bd16b?auto=format&fit=crop&w=600&q=80",
    "Accessories": "https://images.unsplash.com/photo-1625842268584-8f3296236761?auto=format&fit=crop&w=600&q=80",
}
FALLBACK_IMAGE_URL = "https://images.unsplash.com/photo-1526738549149-8e07eca6c147?auto=format&fit=crop&w=600&q=80"


def _headers(prefer: str = "return=representation") -> dict[str, str]:
    headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Authorization": f"Bearer {SUPABASE_PUBLISHABLE_KEY}",
        "Content-Type": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    return headers


def hash_password(password: str) -> str:
    return hashlib.sha256(f"{PASSWORD_SALT}:{password}".encode("utf-8")).hexdigest()


def compute_stock_tag(stock: int, low_threshold: int, over_threshold: int) -> tuple[str, str]:
    if stock <= 0:
        return ("Out of Stock", "red")
    if stock <= low_threshold:
        return ("Low Stock", "amber")
    if stock >= over_threshold:
        return ("Over-Stock", "purple")
    return ("Optimal Stock", "teal")


def format_inventory_item(raw: dict[str, Any]) -> InventoryItem:
    price = float(raw.get("price", 0.0))
    orig_price = round(price * 1.35, 2)
    stock = int(raw.get("stock", 0))
    low_th = int(raw.get("low_stock_threshold", 10))
    over_th = int(raw.get("over_stock_threshold", 50))
    is_active = bool(raw.get("is_active", True))
    category = str(raw.get("category", "Electronics"))
    raw_img = str(raw.get("image_url") or "").strip()
    image_url = raw_img if raw_img else DEFAULT_CATEGORY_IMAGES.get(category, FALLBACK_IMAGE_URL)

    stock_tag, stock_color = compute_stock_tag(stock, low_th, over_th)
    updated_raw = str(raw.get("updated_at", ""))
    updated_fmt = updated_raw[:19].replace("T", " ") if updated_raw else "Just now"

    return InventoryItem(
        id=int(raw.get("id", 0)),
        sku=str(raw.get("sku", "")),
        name=str(raw.get("name", "")),
        category=category,
        description=str(raw.get("description", "")),
        image_url=image_url,
        price=price,
        price_fmt=f"₱{price:,.2f}",
        original_price_fmt=f"₱{orig_price:,.2f}",
        stock=stock,
        low_stock_threshold=low_th,
        over_stock_threshold=over_th,
        is_active=is_active,
        status_label="Active" if is_active else "Archived",
        stock_tag=stock_tag,
        stock_color=stock_color,
        updated_at=updated_fmt,
    )


def format_order_record(raw: dict[str, Any], order_items: list[dict[str, Any]]) -> OrderRecord:
    total_amount = float(raw.get("total_amount", 0.0))
    status = str(raw.get("status", "Pending"))
    status_colors = {
        "Pending": "amber",
        "Processing": "blue",
        "Completed": "green",
        "Cancelled": "red",
    }
    created_raw = str(raw.get("created_at", ""))
    created_fmt = created_raw[:19].replace("T", " ") if created_raw else ""

    item_parts: list[str] = []
    for oi in order_items:
        qty = int(oi.get("quantity", 1))
        name = str(oi.get("item_name", "Item"))
        sub = float(oi.get("subtotal", 0.0))
        item_parts.append(f"{qty}x {name} (₱{sub:,.2f})")

    summary = " • ".join(item_parts) if item_parts else "No items"

    return OrderRecord(
        id=int(raw.get("id", 0)),
        order_number=str(raw.get("order_number", "")),
        user_id=str(raw.get("user_id", "")),
        customer_name=str(raw.get("customer_name", "")),
        customer_email=str(raw.get("customer_email", "")),
        total_items=int(raw.get("total_items", 0)),
        total_amount=total_amount,
        total_amount_fmt=f"₱{total_amount:,.2f}",
        status=status,
        status_color=status_colors.get(status, "gray"),
        delivery_location=str(raw.get("delivery_location") or "Standard Campus Address"),
        payment_method=str(raw.get("payment_method") or "Cash on Delivery (COD)"),
        notes=str(raw.get("notes", "")),
        created_at=created_raw,
        created_at_fmt=created_fmt,
        items_summary=summary,
    )


def authenticate_user(identifier: str, password: str) -> tuple[UserRecord | None, str]:
    clean_id = identifier.strip()
    if not clean_id or not password:
        return None, "Please enter username/email and password."

    pw_hash = hash_password(password)
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{REST_BASE_URL}/users",
            params={
                "or": f"(username.eq.{clean_id},email.eq.{clean_id})",
                "select": "*",
                "limit": "1",
            },
            headers=_headers(""),
        )
        if resp.status_code != 200:
            return None, "Authentication service unavailable."
        rows = resp.json()
        if not rows:
            return None, "Account not found."

        user_row = rows[0]
        if user_row.get("password_hash") != pw_hash:
            return None, "Invalid password."
        if not user_row.get("is_active", True):
            return None, "Account deactivated."

        user = UserRecord(
            id=str(user_row["id"]),
            username=str(user_row["username"]),
            email=str(user_row["email"]),
            full_name=str(user_row["full_name"]),
            role=str(user_row["role"]),
            is_active=bool(user_row.get("is_active", True)),
            delivery_location=str(user_row.get("delivery_location") or ""),
            payment_method=str(user_row.get("payment_method") or "Cash on Delivery (COD)"),
            onboarding_completed=bool(user_row.get("onboarding_completed", False)),
            created_at=str(user_row.get("created_at", "")),
        )
        return user, "Success"


USERNAME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{2,19}$")
FULL_NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s.'-]{1,59}$")
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def validate_registration_inputs(
    username: str,
    full_name: str,
    email: str,
    password: str,
) -> str:
    """Strictly validate account creation inputs. Returns empty string if valid, or error message."""
    raw_user = username.strip()
    raw_name = " ".join(full_name.strip().split())
    raw_email = email.strip().lower()

    if not raw_user or not raw_name or not raw_email or not password:
        return "All fields (Username, Full Name, Email, and Password) are required."

    if not USERNAME_PATTERN.match(raw_user):
        return (
            "Invalid Username: Must be 3–20 characters, start with a letter, "
            "and contain only letters, numbers, or underscores (no spaces)."
        )

    letter_count = sum(1 for c in raw_name if c.isalpha())
    if not FULL_NAME_PATTERN.match(raw_name) or letter_count < 3:
        return (
            "Invalid Full Name: Enter at least 3 letters using letters and spaces only "
            "(no numbers or special symbols)."
        )

    if ".." in raw_email or not EMAIL_PATTERN.match(raw_email):
        return "Invalid Email: Please enter a valid email address (e.g., user@example.com)."

    if len(password) < 6:
        return "Invalid Password: Password must be at least 6 characters long."
    if any(c.isspace() for c in password):
        return "Invalid Password: Password cannot contain spaces."
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return "Invalid Password: Must include at least one letter and one number."

    return ""


def register_user(
    username: str,
    email: str,
    full_name: str,
    password: str,
    role: str = "user",
) -> tuple[UserRecord | None, str]:
    validation_error = validate_registration_inputs(
        username=username,
        full_name=full_name,
        email=email,
        password=password,
    )
    if validation_error:
        return None, validation_error

    clean_user = username.strip().lower()
    clean_email = email.strip().lower()
    clean_name = " ".join(full_name.strip().split())
    clean_role = role if role in ("admin", "user") else "user"

    payload = {
        "username": clean_user,
        "email": clean_email,
        "full_name": clean_name,
        "password_hash": hash_password(password),
        "role": clean_role,
        "is_active": True,
    }
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            f"{REST_BASE_URL}/users",
            json=payload,
            headers=_headers(),
        )
        if resp.status_code not in (200, 201):
            if "duplicate key" in resp.text or "23505" in resp.text:
                return None, "Username or email already exists."
            return None, "Registration failed."

        row = resp.json()[0]
        return (
            UserRecord(
                id=str(row["id"]),
                username=str(row["username"]),
                email=str(row["email"]),
                full_name=str(row["full_name"]),
                role=str(row["role"]),
                is_active=bool(row.get("is_active", True)),
                delivery_location=str(row.get("delivery_location") or ""),
                payment_method=str(row.get("payment_method") or "Cash on Delivery (COD)"),
                onboarding_completed=bool(row.get("onboarding_completed", False)),
                created_at=str(row.get("created_at", "")),
            ),
            "Account created!",
        )


def create_session_token(user: UserRecord) -> SessionRecord | None:
    token = f"sess_{secrets.token_urlsafe(24)}"
    now = datetime.datetime.now(datetime.timezone.utc)
    expires = now + datetime.timedelta(hours=24)

    payload = {
        "token": token,
        "user_id": user["id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "role": user["role"],
        "expires_at": expires.isoformat(),
    }
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            f"{REST_BASE_URL}/sessions",
            json=payload,
            headers=_headers(),
        )
        if resp.status_code in (200, 201) and resp.json():
            row = resp.json()[0]
            return SessionRecord(
                token=str(row["token"]),
                user_id=str(row["user_id"]),
                username=str(row["username"]),
                full_name=str(row["full_name"]),
                role=str(row["role"]),
                expires_at=str(row["expires_at"])[:19].replace("T", " "),
                created_at=str(row.get("created_at", ""))[:19].replace("T", " "),
            )
    return None


def validate_session_token(token: str) -> tuple[SessionRecord | None, UserRecord | None]:
    if not token or not token.startswith("sess_"):
        return None, None

    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{REST_BASE_URL}/sessions",
            params={"token": f"eq.{token}", "select": "*", "limit": "1"},
            headers=_headers(""),
        )
        if resp.status_code != 200 or not resp.json():
            return None, None

        sess_row = resp.json()[0]
        expires_raw = str(sess_row.get("expires_at", ""))
        try:
            exp_dt = datetime.datetime.fromisoformat(expires_raw.replace("Z", "+00:00"))
            if exp_dt < datetime.datetime.now(datetime.timezone.utc):
                revoke_session_token(token)
                return None, None
        except ValueError:
            pass

        user_resp = client.get(
            f"{REST_BASE_URL}/users",
            params={"id": f"eq.{sess_row['user_id']}", "select": "*", "limit": "1"},
            headers=_headers(""),
        )
        if user_resp.status_code != 200 or not user_resp.json():
            return None, None

        u_row = user_resp.json()[0]
        if not u_row.get("is_active", True):
            return None, None

        session_rec = SessionRecord(
            token=str(sess_row["token"]),
            user_id=str(sess_row["user_id"]),
            username=str(sess_row["username"]),
            full_name=str(sess_row["full_name"]),
            role=str(u_row["role"]),
            expires_at=expires_raw[:19].replace("T", " "),
            created_at=str(sess_row.get("created_at", ""))[:19].replace("T", " "),
        )
        user_rec = UserRecord(
            id=str(u_row["id"]),
            username=str(u_row["username"]),
            email=str(u_row["email"]),
            full_name=str(u_row["full_name"]),
            role=str(u_row["role"]),
            is_active=bool(u_row.get("is_active", True)),
            delivery_location=str(u_row.get("delivery_location") or ""),
            payment_method=str(u_row.get("payment_method") or "Cash on Delivery (COD)"),
            onboarding_completed=bool(u_row.get("onboarding_completed", False)),
            created_at=str(u_row.get("created_at", "")),
        )
        return session_rec, user_rec


def save_user_onboarding_in_db(
    user_id: str,
    delivery_location: str,
    payment_method: str = "Cash on Delivery (COD)",
) -> tuple[bool, str]:
    """Save user's onboarding delivery location and Cash on Delivery payment method in Supabase."""
    clean_loc = " ".join(delivery_location.strip().split())
    if len(clean_loc) < 5 or sum(1 for c in clean_loc if c.isalpha()) < 3:
        return (
            False,
            "Please enter a valid delivery location (at least 5 characters with street/city name).",
        )

    payload = {
        "delivery_location": clean_loc,
        "payment_method": "Cash on Delivery (COD)",
        "onboarding_completed": True,
    }
    with httpx.Client(timeout=10.0) as client:
        resp = client.patch(
            f"{REST_BASE_URL}/users",
            params={"id": f"eq.{user_id}"},
            json=payload,
            headers=_headers(),
        )
        if resp.status_code in (200, 204):
            return True, "Delivery location & Cash on Delivery preference saved!"
        return False, "Could not save onboarding profile."


def revoke_session_token(token: str) -> bool:
    if not token:
        return False
    with httpx.Client(timeout=10.0) as client:
        resp = client.delete(
            f"{REST_BASE_URL}/sessions",
            params={"token": f"eq.{token}"},
            headers=_headers(""),
        )
        return resp.status_code in (200, 204)


def fetch_inventory_items() -> list[InventoryItem]:
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{REST_BASE_URL}/inventory_items",
            params={"select": "*", "order": "id.asc"},
            headers=_headers(""),
        )
        if resp.status_code == 200:
            return [format_inventory_item(row) for row in resp.json()]
    return []


def create_inventory_item(payload: dict[str, Any]) -> tuple[InventoryItem | None, str]:
    if not payload.get("image_url"):
        cat = str(payload.get("category", "Electronics"))
        payload["image_url"] = DEFAULT_CATEGORY_IMAGES.get(cat, FALLBACK_IMAGE_URL)
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            f"{REST_BASE_URL}/inventory_items",
            json=payload,
            headers=_headers(),
        )
        if resp.status_code in (200, 201) and resp.json():
            return format_inventory_item(resp.json()[0]), "Item added."
        if "duplicate key" in resp.text or "23505" in resp.text:
            return None, "SKU already exists."
        return None, "Failed to create item."


def update_inventory_item(item_id: int, payload: dict[str, Any]) -> tuple[InventoryItem | None, str]:
    payload["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with httpx.Client(timeout=10.0) as client:
        resp = client.patch(
            f"{REST_BASE_URL}/inventory_items",
            params={"id": f"eq.{item_id}"},
            json=payload,
            headers=_headers(),
        )
        if resp.status_code in (200, 204):
            rows = resp.json() if resp.text else []
            if rows:
                return format_inventory_item(rows[0]), "Item updated."
            return None, "Item updated."
        if "duplicate key" in resp.text or "23505" in resp.text:
            return None, "SKU conflict."
        return None, "Failed to update item."


def delete_inventory_item(item_id: int) -> tuple[bool, str]:
    with httpx.Client(timeout=10.0) as client:
        # Unlink any historical order_items referencing this item so FK constraints never block deletion
        client.patch(
            f"{REST_BASE_URL}/order_items",
            params={"item_id": f"eq.{item_id}"},
            json={"item_id": None},
            headers=_headers(""),
        )
        resp = client.delete(
            f"{REST_BASE_URL}/inventory_items",
            params={"id": f"eq.{item_id}"},
            headers=_headers(""),
        )
        if resp.status_code in (200, 204):
            return True, "Item deleted."
        # Fallback if item_id column in DB is still NOT NULL: remove dependent order_items lines
        if resp.status_code == 409 or "23503" in resp.text:
            client.delete(
                f"{REST_BASE_URL}/order_items",
                params={"item_id": f"eq.{item_id}"},
                headers=_headers(""),
            )
            retry = client.delete(
                f"{REST_BASE_URL}/inventory_items",
                params={"id": f"eq.{item_id}"},
                headers=_headers(""),
            )
            if retry.status_code in (200, 204):
                return True, "Item deleted."
        return False, "Failed to delete item."


def fetch_orders(user_id: str | None = None) -> list[OrderRecord]:
    params: dict[str, str] = {"select": "*", "order": "id.desc"}
    if user_id:
        params["user_id"] = f"eq.{user_id}"

    with httpx.Client(timeout=10.0) as client:
        orders_resp = client.get(
            f"{REST_BASE_URL}/orders",
            params=params,
            headers=_headers(""),
        )
        if orders_resp.status_code != 200:
            return []
        orders_raw = orders_resp.json()
        if not orders_raw:
            return []

        items_resp = client.get(
            f"{REST_BASE_URL}/order_items",
            params={"select": "*", "order": "id.asc"},
            headers=_headers(""),
        )
        all_order_items = items_resp.json() if items_resp.status_code == 200 else []

        items_by_order: dict[int, list[dict[str, Any]]] = {}
        for oi in all_order_items:
            oid = int(oi.get("order_id", 0))
            items_by_order.setdefault(oid, []).append(oi)

        return [
            format_order_record(o_row, items_by_order.get(int(o_row["id"]), []))
            for o_row in orders_raw
        ]


def process_checkout_order(
    user: UserRecord,
    cart_items: list[CartItem],
    notes: str,
    delivery_location: str = "",
    payment_method: str = "Cash on Delivery (COD)",
) -> tuple[OrderRecord | None, str]:
    if not cart_items:
        return None, "Cart is empty."

    clean_location = delivery_location.strip() or user.get("delivery_location", "").strip()
    if not clean_location:
        return None, "Please enter your delivery location before checking out."

    clean_payment = "Cash on Delivery (COD)"

    with httpx.Client(timeout=15.0) as client:
        live_items_map: dict[int, dict[str, Any]] = {}
        for c_item in cart_items:
            iid = c_item["item_id"]
            r = client.get(
                f"{REST_BASE_URL}/inventory_items",
                params={"id": f"eq.{iid}", "select": "*"},
                headers=_headers(""),
            )
            if r.status_code != 200 or not r.json():
                return None, f"'{c_item['name']}' is unavailable."
            db_item = r.json()[0]
            if not db_item.get("is_active", True):
                return None, f"'{c_item['name']}' is inactive."
            available_stock = int(db_item.get("stock", 0))
            if c_item["quantity"] > available_stock:
                return (
                    None,
                    f"Only {available_stock} left for '{c_item['name']}'.",
                )
            live_items_map[iid] = db_item

        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        for c_item in cart_items:
            iid = c_item["item_id"]
            current_stock = int(live_items_map[iid]["stock"])
            new_stock = max(0, current_stock - c_item["quantity"])
            patch_resp = client.patch(
                f"{REST_BASE_URL}/inventory_items",
                params={"id": f"eq.{iid}"},
                json={"stock": new_stock, "updated_at": now_iso},
                headers=_headers(),
            )
            if patch_resp.status_code not in (200, 204):
                return None, f"Failed to update stock for {c_item['name']}."

        total_qty = sum(c["quantity"] for c in cart_items)
        total_amount = round(sum(c["subtotal"] for c in cart_items), 2)
        order_number = f"NX-{datetime.datetime.now().strftime('%m%d')}-{secrets.token_hex(2).upper()}"

        order_payload = {
            "order_number": order_number,
            "user_id": user["id"],
            "customer_name": user["full_name"],
            "customer_email": user["email"],
            "total_items": total_qty,
            "total_amount": total_amount,
            "status": "Pending",
            "delivery_location": clean_location,
            "payment_method": clean_payment,
            "notes": notes.strip() or f"{clean_payment} • Deliver to: {clean_location}",
        }
        order_resp = client.post(
            f"{REST_BASE_URL}/orders",
            json=order_payload,
            headers=_headers(),
        )
        # Fallback if orders table schema cache hasn't reloaded new columns yet
        if order_resp.status_code not in (200, 201):
            fallback_payload = {
                "order_number": order_number,
                "user_id": user["id"],
                "customer_name": user["full_name"],
                "customer_email": user["email"],
                "total_items": total_qty,
                "total_amount": total_amount,
                "status": "Pending",
                "notes": f"[{clean_payment}] Address: {clean_location}"
                + (f" | Note: {notes.strip()}" if notes.strip() else ""),
            }
            order_resp = client.post(
                f"{REST_BASE_URL}/orders",
                json=fallback_payload,
                headers=_headers(),
            )
        if order_resp.status_code not in (200, 201) or not order_resp.json():
            return None, "Could not place order."

        created_order = order_resp.json()[0]
        order_id = int(created_order["id"])

        line_payloads = [
            {
                "order_id": order_id,
                "item_id": c["item_id"],
                "item_name": c["name"],
                "sku": c["sku"],
                "unit_price": c["unit_price"],
                "quantity": c["quantity"],
                "subtotal": c["subtotal"],
            }
            for c in cart_items
        ]
        oi_resp = client.post(
            f"{REST_BASE_URL}/order_items",
            json=line_payloads,
            headers=_headers(),
        )
        created_lines = oi_resp.json() if oi_resp.status_code in (200, 201) else line_payloads
        return (
            format_order_record(created_order, created_lines),
            f"Order {order_number} confirmed!",
        )


def update_order_status_in_db(order_id: int, new_status: str) -> tuple[bool, str]:
    if new_status not in ("Pending", "Processing", "Completed", "Cancelled"):
        return False, "Invalid status."

    with httpx.Client(timeout=10.0) as client:
        cur_resp = client.get(
            f"{REST_BASE_URL}/orders",
            params={"id": f"eq.{order_id}", "select": "*"},
            headers=_headers(""),
        )
        if cur_resp.status_code != 200 or not cur_resp.json():
            return False, "Order not found."
        old_status = str(cur_resp.json()[0].get("status", "Pending"))

        resp = client.patch(
            f"{REST_BASE_URL}/orders",
            params={"id": f"eq.{order_id}"},
            json={"status": new_status},
            headers=_headers(),
        )
        if resp.status_code not in (200, 204):
            return False, "Failed to update status."

        if new_status == "Cancelled" and old_status != "Cancelled":
            oi_resp = client.get(
                f"{REST_BASE_URL}/order_items",
                params={"order_id": f"eq.{order_id}", "select": "*"},
                headers=_headers(""),
            )
            if oi_resp.status_code == 200:
                for line in oi_resp.json():
                    iid = line.get("item_id")
                    qty = int(line.get("quantity", 0))
                    if iid and qty > 0:
                        ir = client.get(
                            f"{REST_BASE_URL}/inventory_items",
                            params={"id": f"eq.{iid}", "select": "stock"},
                            headers=_headers(""),
                        )
                        if ir.status_code == 200 and ir.json():
                            cur_stock = int(ir.json()[0]["stock"])
                            client.patch(
                                f"{REST_BASE_URL}/inventory_items",
                                params={"id": f"eq.{iid}"},
                                json={"stock": cur_stock + qty},
                                headers=_headers(""),
                            )
            return True, f"Order #{order_id} cancelled & stock restored."

        if old_status == "Cancelled" and new_status != "Cancelled":
            oi_resp = client.get(
                f"{REST_BASE_URL}/order_items",
                params={"order_id": f"eq.{order_id}", "select": "*"},
                headers=_headers(""),
            )
            if oi_resp.status_code == 200:
                for line in oi_resp.json():
                    iid = line.get("item_id")
                    qty = int(line.get("quantity", 0))
                    if iid and qty > 0:
                        ir = client.get(
                            f"{REST_BASE_URL}/inventory_items",
                            params={"id": f"eq.{iid}", "select": "stock"},
                            headers=_headers(""),
                        )
                        if ir.status_code == 200 and ir.json():
                            cur_stock = int(ir.json()[0]["stock"])
                            client.patch(
                                f"{REST_BASE_URL}/inventory_items",
                                params={"id": f"eq.{iid}"},
                                json={"stock": max(0, cur_stock - qty)},
                                headers=_headers(""),
                            )
            return True, f"Order #{order_id} reactivated ({new_status}) & stock deducted."

        return True, f"Order #{order_id} marked {new_status}."


def delete_order_in_db(order_id: int) -> tuple[bool, str]:
    """Delete an order and its line items (restoring stock first if the order was active)."""
    with httpx.Client(timeout=10.0) as client:
        cur_resp = client.get(
            f"{REST_BASE_URL}/orders",
            params={"id": f"eq.{order_id}", "select": "*"},
            headers=_headers(""),
        )
        if cur_resp.status_code != 200 or not cur_resp.json():
            return False, "Order not found."

        order_row = cur_resp.json()[0]
        old_status = str(order_row.get("status", "Pending"))

        # Restore stock if deleting an uncancelled, non-completed order
        if old_status in ("Pending", "Processing"):
            oi_resp = client.get(
                f"{REST_BASE_URL}/order_items",
                params={"order_id": f"eq.{order_id}", "select": "*"},
                headers=_headers(""),
            )
            if oi_resp.status_code == 200:
                for line in oi_resp.json():
                    iid = line.get("item_id")
                    qty = int(line.get("quantity", 0))
                    if iid and qty > 0:
                        ir = client.get(
                            f"{REST_BASE_URL}/inventory_items",
                            params={"id": f"eq.{iid}", "select": "stock"},
                            headers=_headers(""),
                        )
                        if ir.status_code == 200 and ir.json():
                            cur_stock = int(ir.json()[0]["stock"])
                            client.patch(
                                f"{REST_BASE_URL}/inventory_items",
                                params={"id": f"eq.{iid}"},
                                json={"stock": cur_stock + qty},
                                headers=_headers(""),
                            )

        client.delete(
            f"{REST_BASE_URL}/order_items",
            params={"order_id": f"eq.{order_id}"},
            headers=_headers(""),
        )
        del_resp = client.delete(
            f"{REST_BASE_URL}/orders",
            params={"id": f"eq.{order_id}"},
            headers=_headers(""),
        )
        if del_resp.status_code in (200, 204):
            return True, f"Order #{order_id} deleted."
        return False, "Failed to delete order."
