"""Supabase PostgREST Service Layer.

Handles CRUD operations, Authentication, Session Token persistence/validation,
Inventory Management, and Atomic Order Checkout.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import secrets
import threading
import time
from typing import Any

import httpx

from it_elective_project.models import (
    ActiveCartSummary,
    CartItem,
    InventoryItem,
    OrderRecord,
    SessionRecord,
    UserRecord,
)
from it_elective_project.services.security import (
    hash_password_secure,
    needs_password_rehash,
    sanitize_login_identifier,
    verify_password_secure,
)

SUPABASE_URL = os.getenv("SUPABASE_URL", "https://cyohbyjgwoprzdhxvmyo.supabase.co").rstrip("/")
REST_BASE_URL = f"{SUPABASE_URL}/rest/v1"
# Prefers SUPABASE_SERVICE_ROLE_KEY (set via Render/local env vars once RLS lockdown is enabled)
SUPABASE_PUBLISHABLE_KEY = (
    os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or os.getenv("SUPABASE_API_KEY")
    or os.getenv("SUPABASE_PUBLISHABLE_KEY")
    or "sb_publishable_nGDVBCQa4taTGxYqrzkfuQ_jISMJhDz"
)
PASSWORD_SALT = "it_elective_reflex_2026"
_REGISTER_LOCK = threading.Lock()

DEFAULT_CATEGORY_IMAGES: dict[str, str] = {
    "Electronics": "https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=600&q=80",
    "Peripherals": "https://images.unsplash.com/photo-1595225476474-87563907a212?auto=format&fit=crop&w=600&q=80",
    "Networking": "https://images.unsplash.com/photo-1544197150-b99a580bb7a8?auto=format&fit=crop&w=600&q=80",
    "Storage": "https://images.unsplash.com/photo-1597872200969-2b65d56bd16b?auto=format&fit=crop&w=600&q=80",
    "Accessories": "https://images.unsplash.com/photo-1625842268584-8f3296236761?auto=format&fit=crop&w=600&q=80",
}
FALLBACK_IMAGE_URL = "https://images.unsplash.com/photo-1526738549149-8e07eca6c147?auto=format&fit=crop&w=600&q=80"


_HTTP_CLIENT: httpx.Client | None = None
_HTTP_CLIENT_LOCK = threading.Lock()
_SCHEMA_CACHE: dict[str, tuple[bool, float]] = {}
_SCHEMA_TTL_SECONDS: float = 300.0


def _get_http_client() -> httpx.Client:
    """Return a shared, thread-safe Keep-Alive HTTP client pool for Supabase PostgREST."""
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
        with _HTTP_CLIENT_LOCK:
            if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
                _HTTP_CLIENT = httpx.Client(
                    timeout=12.0,
                    limits=httpx.Limits(
                        max_connections=30,
                        max_keepalive_connections=15,
                        keepalive_expiry=60.0,
                    ),
                )
    return _HTTP_CLIENT


def _schema_flag(key: str) -> bool | None:
    entry = _SCHEMA_CACHE.get(key)
    if entry is None:
        return None
    val, exp = entry
    if time.monotonic() > exp:
        _SCHEMA_CACHE.pop(key, None)
        return None
    return val


def _set_schema_flag(key: str, available: bool) -> None:
    _SCHEMA_CACHE[key] = (available, time.monotonic() + _SCHEMA_TTL_SECONDS)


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
    """Hash passwords using PBKDF2-HMAC-SHA256 with a unique per-user cryptographic salt."""
    return hash_password_secure(password)


def compute_stock_tag(stock: int, low_threshold: int, over_threshold: int) -> tuple[str, str]:
    if stock <= 0:
        return ("Out of Stock", "red")
    if stock <= low_threshold:
        return ("Low Stock", "amber")
    if stock >= over_threshold:
        return ("Over-Stock", "purple")
    return ("Optimal Stock", "teal")


_TRASH_PREFIX = "[TRASH] "


def _format_order_timestamp(raw_iso: str) -> tuple[str, str, bool]:
    """Parse ISO UTC timestamp into local readable string, relative 'ago' text, and is_new flag."""
    if not raw_iso:
        return "Just now", "Just now", True
    try:
        cleaned = raw_iso.strip().replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        local_dt = dt.astimezone()
        hour_12 = local_dt.strftime("%I").lstrip("0") or "12"
        fmt = f"{local_dt.strftime('%b %d, %Y')} • {hour_12}:{local_dt.strftime('%M %p')}"

        now_utc = datetime.datetime.now(datetime.timezone.utc)
        delta_sec = max(0, int((now_utc - dt.astimezone(datetime.timezone.utc)).total_seconds()))
        is_new = delta_sec < 900  # Placed within last 15 minutes
        if delta_sec < 60:
            ago = "Just now"
        elif delta_sec < 3600:
            ago = f"{delta_sec // 60}m ago"
        elif delta_sec < 86400:
            ago = f"{delta_sec // 3600}h ago"
        elif delta_sec < 172800:
            ago = "Yesterday"
        elif delta_sec < 2592000:
            ago = f"{delta_sec // 86400}d ago"
        else:
            ago = local_dt.strftime("%b %d, %Y")
        return fmt, ago, is_new
    except Exception:
        fallback = raw_iso[:19].replace("T", " ")
        return fallback, fallback, False


def format_inventory_item(raw: dict[str, Any]) -> InventoryItem:
    price = float(raw.get("price", 0.0))
    orig_price = round(price * 1.35, 2)
    stock = int(raw.get("stock", 0))
    low_th = int(raw.get("low_stock_threshold", 10))
    over_th = int(raw.get("over_stock_threshold", 50))
    raw_desc = str(raw.get("description") or "")
    is_trashed = bool(raw.get("deleted_at")) or raw_desc.startswith(_TRASH_PREFIX)
    clean_desc = raw_desc[len(_TRASH_PREFIX) :] if raw_desc.startswith(_TRASH_PREFIX) else raw_desc
    is_active = False if is_trashed else bool(raw.get("is_active", True))
    category = str(raw.get("category", "Electronics"))
    raw_img = str(raw.get("image_url") or "").strip()
    image_url = raw_img if raw_img else DEFAULT_CATEGORY_IMAGES.get(category, FALLBACK_IMAGE_URL)

    stock_tag, stock_color = compute_stock_tag(stock, low_th, over_th)
    updated_raw = str(raw.get("updated_at", ""))
    created_raw = str(raw.get("created_at") or updated_raw)
    updated_fmt = updated_raw[:19].replace("T", " ") if updated_raw else "Just now"

    return InventoryItem(
        id=int(raw.get("id", 0)),
        sku=str(raw.get("sku", "")),
        name=str(raw.get("name", "")),
        category=category,
        description=clean_desc,
        image_url=image_url,
        price=price,
        price_fmt=f"₱{price:,.2f}",
        original_price_fmt=f"₱{orig_price:,.2f}",
        stock=stock,
        low_stock_threshold=low_th,
        over_stock_threshold=over_th,
        is_active=is_active,
        is_trashed=is_trashed,
        status_label="Trashed" if is_trashed else ("Active" if is_active else "Archived"),
        stock_tag=stock_tag,
        stock_color=stock_color,
        created_at=created_raw,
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
    created_fmt, created_ago, is_new = _format_order_timestamp(created_raw)

    raw_notes = str(raw.get("notes") or "")
    is_trashed = bool(raw.get("deleted_at")) or raw_notes.startswith(_TRASH_PREFIX)
    clean_notes = raw_notes[len(_TRASH_PREFIX) :] if raw_notes.startswith(_TRASH_PREFIX) else raw_notes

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
        notes=clean_notes,
        created_at=created_raw,
        created_at_fmt=created_fmt,
        created_at_ago=created_ago,
        is_new_order=is_new,
        is_trashed=is_trashed,
        items_summary=summary,
    )


def authenticate_user(identifier: str, password: str) -> tuple[UserRecord | None, str]:
    """Authenticate a user safely (immune to SQLi / PostgREST filter injection & account enumeration)."""
    if not identifier or not password:
        return None, "Please enter username/email and password."
    if len(password) > 128:
        return None, "Invalid username/email or password."

    id_kind, clean_id = sanitize_login_identifier(identifier)
    if not id_kind:
        return None, "Invalid username/email or password."

    # Query a single exact column (no unescaped `or=(...)` PostgREST filter interpolation)
    query_params: dict[str, str] = {"select": "*", "limit": "1"}
    if id_kind == "email":
        query_params["email"] = f"ilike.{clean_id}"
    else:
        query_params["username"] = f"ilike.{clean_id}"

    client = _get_http_client()
    resp = client.get(
        f"{REST_BASE_URL}/users",
        params=query_params,
        headers=_headers(""),
    )
    if resp.status_code != 200:
        return None, "Authentication service unavailable."
    rows = resp.json()
    if not rows:
        return None, "Invalid username/email or password."

    user_row = rows[0]
    stored_hash = str(user_row.get("password_hash") or "")
    if not verify_password_secure(password, stored_hash):
        return None, "Invalid username/email or password."
    if not user_row.get("is_active", True):
        return None, "Account deactivated."

    # Transparently upgrade legacy SHA-256 hashes to salted PBKDF2-HMAC-SHA256 on successful login
    if needs_password_rehash(stored_hash):
        try:
            client.patch(
                f"{REST_BASE_URL}/users",
                params={"id": f"eq.{user_row['id']}"},
                json={"password_hash": hash_password_secure(password)},
                headers=_headers(""),
            )
        except Exception:
            pass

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
    if len(password) > 128:
        return "Invalid Password: Password must be 128 characters or fewer."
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

    client = _get_http_client()

    with _REGISTER_LOCK:
        # Strict case-insensitive uniqueness check on BOTH username and email before insert
        u_check = client.get(
            f"{REST_BASE_URL}/users",
            params={"username": f"ilike.{clean_user}", "select": "id", "limit": "1"},
            headers=_headers(""),
        )
        if u_check.status_code == 200 and u_check.json():
            return None, "That username is already taken. Please choose another."

        e_check = client.get(
            f"{REST_BASE_URL}/users",
            params={"email": f"ilike.{clean_email}", "select": "id", "limit": "1"},
            headers=_headers(""),
        )
        if e_check.status_code == 200 and e_check.json():
            return None, "An account with this email already exists. Please log in instead."

        payload = {
            "username": clean_user,
            "email": clean_email,
            "full_name": clean_name,
            "password_hash": hash_password_secure(password),
            "role": clean_role,
            "is_active": True,
        }
        resp = client.post(
            f"{REST_BASE_URL}/users",
            json=payload,
            headers=_headers(),
        )
        if resp.status_code not in (200, 201):
            err_lower = resp.text.lower()
            if "duplicate key" in err_lower or "23505" in err_lower:
                if "email" in err_lower:
                    return None, "An account with this email already exists. Please log in instead."
                if "username" in err_lower:
                    return None, "That username is already taken. Please choose another."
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
    client = _get_http_client()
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

    client = _get_http_client()
    # Single round-trip embedded join (sessions + users)
    resp = client.get(
        f"{REST_BASE_URL}/sessions",
        params={"token": f"eq.{token}", "select": "*,users(*)", "limit": "1"},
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

    u_row = sess_row.get("users")
    if isinstance(u_row, list):
        u_row = u_row[0] if u_row else None
    if not isinstance(u_row, dict):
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
    client = _get_http_client()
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
    client = _get_http_client()
    resp = client.delete(
        f"{REST_BASE_URL}/sessions",
        params={"token": f"eq.{token}"},
        headers=_headers(""),
    )
    return resp.status_code in (200, 204)


def fetch_inventory_items() -> list[InventoryItem]:
    client = _get_http_client()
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
    client = _get_http_client()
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
    client = _get_http_client()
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


def trash_inventory_item(item_id: int, current_desc: str = "") -> tuple[InventoryItem | None, str]:
    """Soft-delete a product into Trash (persists via `deleted_at` or fallback marker)."""
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clean_desc = (
        current_desc[len(_TRASH_PREFIX) :]
        if current_desc.startswith(_TRASH_PREFIX)
        else current_desc
    )
    client = _get_http_client()
    if _schema_flag("deleted_at_inv") is not False:
        resp = client.patch(
            f"{REST_BASE_URL}/inventory_items",
            params={"id": f"eq.{item_id}"},
            json={"is_active": False, "deleted_at": now_iso, "updated_at": now_iso},
            headers=_headers(),
        )
        if resp.status_code in (200, 204):
            _set_schema_flag("deleted_at_inv", True)
            rows = resp.json() if resp.text else []
            return (format_inventory_item(rows[0]) if rows else None), "Moved to Trash."
        _set_schema_flag("deleted_at_inv", False)

    fb = client.patch(
        f"{REST_BASE_URL}/inventory_items",
        params={"id": f"eq.{item_id}"},
        json={
            "is_active": False,
            "description": f"{_TRASH_PREFIX}{clean_desc}",
            "updated_at": now_iso,
        },
        headers=_headers(),
    )
    if fb.status_code in (200, 204):
        rows = fb.json() if fb.text else []
        return (format_inventory_item(rows[0]) if rows else None), "Moved to Trash."
    return None, "Failed to move item to Trash."


def restore_trashed_inventory_item(
    item_id: int, current_desc: str = ""
) -> tuple[InventoryItem | None, str]:
    """Restore a trashed product back to Active Inventory."""
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clean_desc = (
        current_desc[len(_TRASH_PREFIX) :]
        if current_desc.startswith(_TRASH_PREFIX)
        else current_desc
    )
    client = _get_http_client()
    if _schema_flag("deleted_at_inv") is not False:
        resp = client.patch(
            f"{REST_BASE_URL}/inventory_items",
            params={"id": f"eq.{item_id}"},
            json={
                "is_active": True,
                "deleted_at": None,
                "description": clean_desc,
                "updated_at": now_iso,
            },
            headers=_headers(),
        )
        if resp.status_code in (200, 204):
            _set_schema_flag("deleted_at_inv", True)
            rows = resp.json() if resp.text else []
            return (format_inventory_item(rows[0]) if rows else None), "Restored from Trash."
        _set_schema_flag("deleted_at_inv", False)

    fb = client.patch(
        f"{REST_BASE_URL}/inventory_items",
        params={"id": f"eq.{item_id}"},
        json={
            "is_active": True,
            "description": clean_desc,
            "updated_at": now_iso,
        },
        headers=_headers(),
    )
    if fb.status_code in (200, 204):
        rows = fb.json() if fb.text else []
        return (format_inventory_item(rows[0]) if rows else None), "Restored from Trash."
    return None, "Failed to restore item."


def trash_order_in_db(order_id: int, current_notes: str = "") -> tuple[bool, str]:
    """Soft-delete an order into Trash (persists via `deleted_at` or fallback marker)."""
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clean_notes = (
        current_notes[len(_TRASH_PREFIX) :]
        if current_notes.startswith(_TRASH_PREFIX)
        else current_notes
    )
    client = _get_http_client()
    if _schema_flag("deleted_at_orders") is not False:
        resp = client.patch(
            f"{REST_BASE_URL}/orders",
            params={"id": f"eq.{order_id}"},
            json={"deleted_at": now_iso},
            headers=_headers(),
        )
        if resp.status_code in (200, 204):
            _set_schema_flag("deleted_at_orders", True)
            return True, f"Order #{order_id} moved to Trash."
        _set_schema_flag("deleted_at_orders", False)

    fb = client.patch(
        f"{REST_BASE_URL}/orders",
        params={"id": f"eq.{order_id}"},
        json={"notes": f"{_TRASH_PREFIX}{clean_notes}"},
        headers=_headers(),
    )
    if fb.status_code in (200, 204):
        return True, f"Order #{order_id} moved to Trash."
    return False, "Failed to move order to Trash."


def restore_trashed_order_in_db(order_id: int, current_notes: str = "") -> tuple[bool, str]:
    """Restore a trashed order back to Orders."""
    clean_notes = (
        current_notes[len(_TRASH_PREFIX) :]
        if current_notes.startswith(_TRASH_PREFIX)
        else current_notes
    )
    client = _get_http_client()
    if _schema_flag("deleted_at_orders") is not False:
        resp = client.patch(
            f"{REST_BASE_URL}/orders",
            params={"id": f"eq.{order_id}"},
            json={"deleted_at": None, "notes": clean_notes},
            headers=_headers(),
        )
        if resp.status_code in (200, 204):
            _set_schema_flag("deleted_at_orders", True)
            return True, f"Order #{order_id} restored from Trash."
        _set_schema_flag("deleted_at_orders", False)

    fb = client.patch(
        f"{REST_BASE_URL}/orders",
        params={"id": f"eq.{order_id}"},
        json={"notes": clean_notes},
        headers=_headers(),
    )
    if fb.status_code in (200, 204):
        return True, f"Order #{order_id} restored from Trash."
    return False, "Failed to restore order."


def delete_inventory_item(item_id: int) -> tuple[bool, str]:
    client = _get_http_client()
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
    """Fetch orders and their line items in a single PostgREST embedded join."""
    params: dict[str, str] = {"select": "*,order_items(*)", "order": "id.desc"}
    if user_id:
        params["user_id"] = f"eq.{user_id}"

    client = _get_http_client()
    orders_resp = client.get(
        f"{REST_BASE_URL}/orders",
        params=params,
        headers=_headers(""),
    )
    if orders_resp.status_code == 200:
        orders_raw = orders_resp.json()
        if not orders_raw:
            return []
        records = [
            format_order_record(
                o_row,
                sorted(
                    o_row.get("order_items") or [],
                    key=lambda x: int(x.get("id", 0)),
                ),
            )
            for o_row in orders_raw
        ]
        if user_id:
            return [o for o in records if not o["is_trashed"]]
        return records

    # Graceful fallback if embedded join ever fails
    fb_params: dict[str, str] = {"select": "*", "order": "id.desc"}
    if user_id:
        fb_params["user_id"] = f"eq.{user_id}"
    fb_resp = client.get(f"{REST_BASE_URL}/orders", params=fb_params, headers=_headers(""))
    if fb_resp.status_code != 200:
        return []
    orders_raw = fb_resp.json()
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
    records = [
        format_order_record(o_row, items_by_order.get(int(o_row["id"]), []))
        for o_row in orders_raw
    ]
    if user_id:
        return [o for o in records if not o["is_trashed"]]
    return records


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

    client = _get_http_client()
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
            return None, f"'{c_item['name']}' has been archived and is unavailable."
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
        # Roll back deducted stock if order insert failed so warehouse counts remain exact
        for c_item in cart_items:
            iid = c_item["item_id"]
            orig_stock = int(live_items_map[iid]["stock"])
            client.patch(
                f"{REST_BASE_URL}/inventory_items",
                params={"id": f"eq.{iid}"},
                json={"stock": orig_stock, "updated_at": now_iso},
                headers=_headers(""),
            )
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

    client = _get_http_client()
    cur_resp = client.get(
        f"{REST_BASE_URL}/orders",
        params={"id": f"eq.{order_id}", "select": "*"},
        headers=_headers(""),
    )
    if cur_resp.status_code != 200 or not cur_resp.json():
        return False, "Order not found."
    old_status = str(cur_resp.json()[0].get("status", "Pending"))

    if old_status == new_status:
        return False, f"Order #{order_id} is already {new_status}."

    # Enforce right e-commerce order lifecycle transitions
    allowed_transitions: dict[str, set[str]] = {
        "Pending": {"Processing", "Cancelled"},
        "Processing": {"Completed", "Cancelled"},
        "Completed": set(),
        "Cancelled": {"Pending"},
    }
    if new_status not in allowed_transitions.get(old_status, set()):
        if old_status == "Completed":
            return False, f"Order #{order_id} is already Completed and finalized."
        if old_status == "Pending" and new_status == "Completed":
            return False, "Move order to 'Processing' before marking it 'Completed'."
        return False, f"Cannot move order from {old_status} to {new_status}."

    # When reopening a Cancelled order back to Pending, verify live stock first before deducting
    reactivate_lines: list[tuple[int, int, int]] = []
    if old_status == "Cancelled" and new_status == "Pending":
        oi_resp = client.get(
            f"{REST_BASE_URL}/order_items",
            params={"order_id": f"eq.{order_id}", "select": "*"},
            headers=_headers(""),
        )
        if oi_resp.status_code == 200:
            for line in oi_resp.json():
                iid = line.get("item_id")
                qty = int(line.get("quantity", 0))
                item_name = str(line.get("item_name", "Item"))
                if iid and qty > 0:
                    ir = client.get(
                        f"{REST_BASE_URL}/inventory_items",
                        params={"id": f"eq.{iid}", "select": "stock,is_active"},
                        headers=_headers(""),
                    )
                    if ir.status_code != 200 or not ir.json():
                        return False, f"Cannot reopen: '{item_name}' no longer exists."
                    row = ir.json()[0]
                    if not row.get("is_active", True):
                        return False, f"Cannot reopen: '{item_name}' is currently archived."
                    cur_stock = int(row["stock"])
                    if cur_stock < qty:
                        return (
                            False,
                            f"Cannot reopen: only {cur_stock} in stock for '{item_name}' (needs {qty}).",
                        )
                    reactivate_lines.append((int(iid), cur_stock, qty))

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

    if old_status == "Cancelled" and new_status == "Pending":
        for iid, cur_stock, qty in reactivate_lines:
            client.patch(
                f"{REST_BASE_URL}/inventory_items",
                params={"id": f"eq.{iid}"},
                json={"stock": max(0, cur_stock - qty)},
                headers=_headers(""),
            )
        return True, f"Order #{order_id} reopened (Pending) & stock reserved."

    return True, f"Order #{order_id} marked {new_status}."


def delete_order_in_db(order_id: int) -> tuple[bool, str]:
    """Delete an order and its line items (restoring stock first if the order was active)."""
    client = _get_http_client()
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


# ---------------------------------------------------------------------------
# Database-Backed Admin Sign-Up PIN (public.app_settings)
# ---------------------------------------------------------------------------

_DEFAULT_ADMIN_PIN = os.getenv("ADMIN_SIGNUP_PIN", "12345").strip() or "12345"
_RUNTIME_FALLBACK_PIN = _DEFAULT_ADMIN_PIN


def get_admin_pin_from_db() -> tuple[str, bool]:
    """Fetch the Admin Sign-Up PIN from Supabase `public.app_settings`."""
    if _schema_flag("app_settings") is False:
        return _RUNTIME_FALLBACK_PIN, False
    try:
        client = _get_http_client()
        resp = client.get(
            f"{REST_BASE_URL}/app_settings",
            params={"setting_key": "eq.admin_signup_pin", "select": "setting_value"},
            headers=_headers(""),
        )
        if resp.status_code == 200:
            _set_schema_flag("app_settings", True)
            rows = resp.json()
            if rows and str(rows[0].get("setting_value", "")).strip():
                return str(rows[0]["setting_value"]).strip(), True
            client.post(
                f"{REST_BASE_URL}/app_settings",
                json={
                    "setting_key": "admin_signup_pin",
                    "setting_value": _DEFAULT_ADMIN_PIN,
                },
                headers=_headers("resolution=merge-duplicates,return=representation"),
            )
            return _DEFAULT_ADMIN_PIN, True
        if resp.status_code == 404 or "PGRST205" in resp.text:
            _set_schema_flag("app_settings", False)
    except Exception:
        pass
    return _RUNTIME_FALLBACK_PIN, False


def verify_admin_pin_in_db(pin_input: str) -> tuple[bool, str]:
    """Verify submitted Admin Sign-Up PIN against Supabase `public.app_settings`."""
    entered = pin_input.strip()
    if not entered:
        return False, "Please enter the Admin PIN."
    stored_pin, _ = get_admin_pin_from_db()
    if secrets.compare_digest(entered, stored_pin):
        return True, "PIN verified. Admin registration unlocked."
    return False, "Incorrect PIN."


def update_admin_pin_in_db(current_pin: str, new_pin: str) -> tuple[bool, str]:
    """Update the Admin Sign-Up PIN in Supabase `public.app_settings` after verifying current PIN."""
    global _RUNTIME_FALLBACK_PIN
    clean_cur = current_pin.strip()
    clean_new = new_pin.strip()

    if len(clean_new) < 4 or len(clean_new) > 16 or " " in clean_new:
        return False, "New PIN must be 4–16 characters with no spaces."

    stored_pin, in_db = get_admin_pin_from_db()
    if not secrets.compare_digest(clean_cur, stored_pin):
        return False, "Current Admin PIN is incorrect."

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        client = _get_http_client()
        resp = client.post(
            f"{REST_BASE_URL}/app_settings",
            params={"on_conflict": "setting_key"},
            json={
                "setting_key": "admin_signup_pin",
                "setting_value": clean_new,
                "updated_at": now_iso,
            },
            headers=_headers("resolution=merge-duplicates,return=representation"),
        )
        if resp.status_code in (200, 201, 204):
            _set_schema_flag("app_settings", True)
            _RUNTIME_FALLBACK_PIN = clean_new
            return True, "Admin Sign-Up PIN updated in Supabase."
        if resp.status_code == 404 or "PGRST205" in resp.text:
            _set_schema_flag("app_settings", False)
            _RUNTIME_FALLBACK_PIN = clean_new
            return (
                True,
                "PIN updated for this session. Run supabase_schema_update.sql in Supabase SQL Editor to persist it permanently.",
            )
    except Exception:
        pass
    return False, "Could not update Admin PIN. Please try again."


# ---------------------------------------------------------------------------
# Persistent Shopper Carts (Added to Cart, Not Checked Out)
# Uses `public.user_cart_items` when migrated, with automatic live Supabase
# persistence in `public.sessions` (`token = "cart_<user_id>"`) + Schema Cache
# so every read/write completes in 1 fast Keep-Alive round-trip.
# ---------------------------------------------------------------------------

_CART_DB_LOCK = threading.Lock()
_CART_SESSION_PREFIX = "cart_"


def hydrate_cart_pairs(
    pairs: list[tuple[int, int]], live_items: list[InventoryItem] | None = None
) -> list[CartItem]:
    """Hydrate (item_id, quantity) pairs against live inventory items."""
    if not pairs:
        return []
    catalog = live_items if live_items else fetch_inventory_items()
    by_id = {i["id"]: i for i in catalog}
    result: list[CartItem] = []
    for iid, qty in pairs:
        live = by_id.get(iid)
        if not live or not live["is_active"] or live["is_trashed"] or live["stock"] <= 0 or qty <= 0:
            continue
        clamped_qty = min(qty, live["stock"])
        sub = round(clamped_qty * live["price"], 2)
        result.append(
            CartItem(
                item_id=live["id"],
                sku=live["sku"],
                name=live["name"],
                category=live["category"],
                image_url=live["image_url"],
                unit_price=live["price"],
                unit_price_fmt=live["price_fmt"],
                quantity=clamped_qty,
                max_stock=live["stock"],
                subtotal=sub,
                subtotal_fmt=f"₱{sub:,.2f}",
            )
        )
    return result


def save_user_cart_in_db(
    user_id: str, cart_items: list[CartItem], username: str = "shopper"
) -> bool:
    """Persist a shopper's active cart in Supabase (`user_cart_items` or `sessions` fallback)."""
    if not user_id:
        return False
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clean_pairs: list[list[int]] = [
        [int(c["item_id"]), int(c["quantity"])]
        for c in cart_items
        if int(c["quantity"]) > 0
    ]
    cart_token = f"{_CART_SESSION_PREFIX}{user_id}"

    with _CART_DB_LOCK:
        try:
            client = _get_http_client()
            # 1. Dedicated `public.user_cart_items` table (skipped when cached as unmigrated)
            if _schema_flag("user_cart_items") is not False:
                del_resp = client.delete(
                    f"{REST_BASE_URL}/user_cart_items",
                    params={"user_id": f"eq.{user_id}"},
                    headers=_headers(""),
                )
                if del_resp.status_code != 404 and "PGRST205" not in del_resp.text:
                    _set_schema_flag("user_cart_items", True)
                    if not clean_pairs:
                        client.delete(
                            f"{REST_BASE_URL}/sessions",
                            params={"token": f"eq.{cart_token}"},
                            headers=_headers(""),
                        )
                        return del_resp.status_code in (200, 204)
                    payload = [
                        {
                            "user_id": user_id,
                            "item_id": iid,
                            "quantity": qty,
                            "updated_at": now_iso,
                        }
                        for iid, qty in clean_pairs
                    ]
                    ins_resp = client.post(
                        f"{REST_BASE_URL}/user_cart_items",
                        json=payload,
                        headers=_headers(""),
                    )
                    return ins_resp.status_code in (200, 201, 204)
                _set_schema_flag("user_cart_items", False)

            # 2. Fast 1-round-trip live Supabase persistence via `public.sessions` (`token="cart_<uid>"`)
            if not clean_pairs:
                rem_resp = client.delete(
                    f"{REST_BASE_URL}/sessions",
                    params={"token": f"eq.{cart_token}"},
                    headers=_headers(""),
                )
                return rem_resp.status_code in (200, 204)

            fb_payload = {
                "token": cart_token,
                "user_id": user_id,
                "username": (username or "shopper")[:50],
                "full_name": json.dumps(clean_pairs),
                "role": "user",
                "expires_at": "2099-12-31T23:59:59+00:00",
                "created_at": now_iso,
            }
            up_resp = client.post(
                f"{REST_BASE_URL}/sessions",
                params={"on_conflict": "token"},
                json=fb_payload,
                headers=_headers("resolution=merge-duplicates,return=representation"),
            )
            return up_resp.status_code in (200, 201, 204)
        except Exception:
            return False


def fetch_user_cart_pairs_from_db(user_id: str) -> tuple[list[tuple[int, int]], bool]:
    """Fetch raw `(item_id, quantity)` cart pairs in 1 round-trip for parallel hydration."""
    if not user_id:
        return [], False
    cart_token = f"{_CART_SESSION_PREFIX}{user_id}"
    try:
        client = _get_http_client()
        if _schema_flag("user_cart_items") is not False:
            resp = client.get(
                f"{REST_BASE_URL}/user_cart_items",
                params={"user_id": f"eq.{user_id}", "select": "item_id,quantity", "order": "id.asc"},
                headers=_headers(""),
            )
            if resp.status_code == 200:
                _set_schema_flag("user_cart_items", True)
                pairs = [
                    (int(row.get("item_id", 0)), int(row.get("quantity", 0)))
                    for row in resp.json()
                    if int(row.get("item_id", 0)) > 0 and int(row.get("quantity", 0)) > 0
                ]
                return pairs, True
            if resp.status_code == 404 or "PGRST205" in resp.text:
                _set_schema_flag("user_cart_items", False)

        fb_resp = client.get(
            f"{REST_BASE_URL}/sessions",
            params={"token": f"eq.{cart_token}", "select": "full_name", "limit": "1"},
            headers=_headers(""),
        )
        if fb_resp.status_code != 200:
            return [], False
        fb_rows = fb_resp.json()
        if not fb_rows:
            return [], True
        raw_json = str(fb_rows[0].get("full_name") or "[]")
        parsed = json.loads(raw_json)
        pairs = [
            (int(entry[0]), int(entry[1]))
            for entry in parsed
            if isinstance(entry, list) and len(entry) == 2
        ]
        return pairs, True
    except Exception:
        return [], False


def fetch_user_cart_from_db(
    user_id: str, live_items: list[InventoryItem] | None = None
) -> tuple[list[CartItem], bool]:
    """Load a shopper's saved cart from Supabase hydrated with live inventory."""
    pairs, ok = fetch_user_cart_pairs_from_db(user_id)
    if not ok:
        return [], False
    return hydrate_cart_pairs(pairs, live_items), True


def fetch_all_active_carts_from_db(
    live_items: list[InventoryItem],
) -> tuple[list[ActiveCartSummary], bool]:
    """Fetch all shoppers with unchecked-out carts from Supabase in 1 Keep-Alive request."""
    catalog = live_items if live_items else fetch_inventory_items()
    grouped: dict[str, list[tuple[int, int, str]]] = {}
    users_by_id: dict[str, dict[str, Any]] = {}

    try:
        client = _get_http_client()
        used_dedicated = False
        if _schema_flag("user_cart_items") is not False:
            c_resp = client.get(
                f"{REST_BASE_URL}/user_cart_items",
                params={"select": "*", "order": "updated_at.desc"},
                headers=_headers(""),
            )
            if c_resp.status_code == 200:
                _set_schema_flag("user_cart_items", True)
                used_dedicated = True
                for row in c_resp.json():
                    uid = str(row.get("user_id", ""))
                    iid = int(row.get("item_id", 0))
                    qty = int(row.get("quantity", 0))
                    ts = str(row.get("updated_at") or "")
                    if uid and iid > 0 and qty > 0:
                        grouped.setdefault(uid, []).append((iid, qty, ts))
            elif c_resp.status_code == 404 or "PGRST205" in c_resp.text:
                _set_schema_flag("user_cart_items", False)

        if not used_dedicated:
            # Single-request embedded join against users!
            fb_resp = client.get(
                f"{REST_BASE_URL}/sessions",
                params={
                    "token": f"like.{_CART_SESSION_PREFIX}*",
                    "select": "token,user_id,username,full_name,created_at,users(id,username,full_name,email,delivery_location)",
                    "order": "created_at.desc",
                },
                headers=_headers(""),
            )
            if fb_resp.status_code != 200:
                return [], False
            for row in fb_resp.json():
                uid = str(row.get("user_id", ""))
                ts = str(row.get("created_at") or "")
                if not uid:
                    continue
                u_embed = row.get("users")
                if isinstance(u_embed, list):
                    u_embed = u_embed[0] if u_embed else None
                if isinstance(u_embed, dict):
                    users_by_id[uid] = u_embed
                try:
                    parsed = json.loads(str(row.get("full_name") or "[]"))
                except Exception:
                    continue
                for entry in parsed:
                    if isinstance(entry, list) and len(entry) == 2:
                        iid, qty = int(entry[0]), int(entry[1])
                        if iid > 0 and qty > 0:
                            grouped.setdefault(uid, []).append((iid, qty, ts))

        if not grouped:
            return [], True

        if not users_by_id:
            u_resp = client.get(
                f"{REST_BASE_URL}/users",
                params={"select": "id,username,full_name,email,delivery_location"},
                headers=_headers(""),
            )
            if u_resp.status_code == 200:
                for u in u_resp.json():
                    users_by_id[str(u["id"])] = u
    except Exception:
        return [], False

    items_by_id = {i["id"]: i for i in catalog}
    summaries: list[ActiveCartSummary] = []
    for uid, rows in grouped.items():
        u = users_by_id.get(uid, {})
        parts: list[str] = []
        total_qty = 0
        total_amt = 0.0
        latest_ts = ""
        for iid, qty, ts in rows:
            live = items_by_id.get(iid)
            if not live or not live["is_active"] or live["is_trashed"] or live["stock"] <= 0 or qty <= 0:
                continue
            clamped = min(qty, live["stock"])
            sub = round(clamped * live["price"], 2)
            total_qty += clamped
            total_amt += sub
            parts.append(f"{clamped}x {live['name']} (₱{sub:,.2f})")
            if ts > latest_ts:
                latest_ts = ts
        if total_qty <= 0:
            continue
        ts_fmt, ts_ago, _ = _format_order_timestamp(latest_ts)
        updated_display = f"{ts_fmt} • {ts_ago}" if ts_ago else (ts_fmt or "Just now")
        summaries.append(
            ActiveCartSummary(
                user_id=uid,
                username=str(u.get("username") or "shopper"),
                full_name=str(u.get("full_name") or "Shopper"),
                email=str(u.get("email") or ""),
                delivery_location=str(u.get("delivery_location") or "Not set yet"),
                total_items=total_qty,
                total_amount=round(total_amt, 2),
                total_amount_fmt=f"₱{total_amt:,.2f}",
                items_summary=" • ".join(parts),
                updated_at_fmt=updated_display,
            )
        )
    return summaries, True


def fetch_order_items_for_reorder(order_id: int) -> list[tuple[int, int]]:
    """Return list of `(item_id, quantity)` for a past order to support 1-click Reorder."""
    try:
        client = _get_http_client()
        resp = client.get(
            f"{REST_BASE_URL}/order_items",
            params={"order_id": f"eq.{order_id}", "select": "item_id,quantity"},
            headers=_headers(""),
        )
        if resp.status_code == 200:
            out: list[tuple[int, int]] = []
            for r in resp.json():
                iid = r.get("item_id")
                qty = int(r.get("quantity", 0))
                if iid and qty > 0:
                    out.append((int(iid), qty))
            return out
    except Exception:
        pass
    return []


# ---------------------------------------------------------------------------
# True Non-Blocking Async PostgREST Helpers (`httpx.AsyncClient`)
# Used by `@rx.event(background=True)` analytics streaming & `/health?deep=1`
# ---------------------------------------------------------------------------


async def fetch_dashboard_snapshot_async() -> tuple[list[InventoryItem], list[OrderRecord], float]:
    """Fetch live inventory and orders concurrently using non-blocking `httpx.AsyncClient`."""
    import asyncio

    t0 = time.monotonic()
    async with httpx.AsyncClient(timeout=12.0) as aclient:
        inv_req = aclient.get(
            f"{REST_BASE_URL}/inventory_items",
            params={"select": "*", "order": "id.asc"},
            headers=_headers(""),
        )
        ord_req = aclient.get(
            f"{REST_BASE_URL}/orders",
            params={"select": "*,order_items(*)", "order": "id.desc"},
            headers=_headers(""),
        )
        inv_resp, ord_resp = await asyncio.gather(inv_req, ord_req)

    if inv_resp.status_code != 200 or ord_resp.status_code != 200:
        raise RuntimeError(
            f"Supabase PostgREST returned status {inv_resp.status_code}/{ord_resp.status_code}"
        )

    items = [format_inventory_item(row) for row in inv_resp.json()]
    orders = [
        format_order_record(
            o_row,
            sorted(o_row.get("order_items") or [], key=lambda x: int(x.get("id", 0))),
        )
        for o_row in ord_resp.json()
    ]
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
    return items, orders, elapsed_ms


async def probe_supabase_health_async() -> tuple[bool, float]:
    """Lightweight non-blocking DB connectivity probe for `/health?deep=1`."""
    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=5.0) as aclient:
            resp = await aclient.get(
                f"{REST_BASE_URL}/inventory_items",
                params={"select": "id", "limit": "1"},
                headers=_headers(""),
            )
        elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
        return resp.status_code == 200, elapsed_ms
    except Exception:
        elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
        return False, elapsed_ms
