"""Authentication, Session Token Management, Admin PIN Gate, and Route Security State."""

from __future__ import annotations

import asyncio

import reflex as rx

from it_elective_project.models import UserRecord
from it_elective_project.services.security import (
    ADMIN_PIN_FAILURE_LIMITER,
    LOGIN_FAILURE_LIMITER,
    REGISTER_RATE_LIMITER,
    format_retry_duration,
    sanitize_login_identifier,
)
from it_elective_project.services.supabase_client import (
    authenticate_user,
    create_session_token,
    register_user,
    revoke_session_token,
    save_user_onboarding_in_db,
    validate_registration_inputs,
    validate_session_token,
    verify_admin_pin_in_db,
)
from it_elective_project.state.sync_bus import broadcast_live_update


class AuthState(rx.State):
    """Manages user authentication, session tokens, admin PIN gate, and route guards."""

    session_token: str = rx.SessionStorage("", name="it_elective_session_token")

    is_authenticated: bool = False
    auth_resolved: bool = False
    is_checking_session: bool = False
    is_logging_out: bool = False
    show_login_password: bool = False
    show_reg_password: bool = False
    show_admin_reg_password: bool = False
    current_user_id: str = ""
    current_username: str = ""
    current_full_name: str = ""
    current_email: str = ""
    current_role: str = ""
    current_delivery_location: str = ""
    current_payment_method: str = "Cash on Delivery (COD)"
    onboarding_completed: bool = False
    session_expires_at: str = ""
    session_created_at: str = ""

    # New User Onboarding Modal state (Delivery Location + Cash on Delivery Only)
    show_onboarding_modal: bool = False
    onboarding_location_input: str = ""
    onboarding_payment_method: str = "Cash on Delivery (COD)"
    onboarding_error: str = ""
    is_saving_onboarding: bool = False
    is_detecting_location: bool = False

    auth_tab: str = "login"
    is_submitting: bool = False
    auth_error: str = ""

    # Login form fields
    login_identifier: str = ""
    login_password: str = ""

    # User Registration form fields (always role="user")
    reg_username: str = ""
    reg_email: str = ""
    reg_full_name: str = ""
    reg_password: str = ""

    # Protected Admin Sign-Up PIN Gate & Form fields (/admin-signup)
    admin_pin_input: str = ""
    admin_pin_unlocked: bool = False
    admin_pin_error: str = ""
    admin_reg_username: str = ""
    admin_reg_email: str = ""
    admin_reg_full_name: str = ""
    admin_reg_password: str = ""

    @rx.var(cache=True)
    def is_admin(self) -> bool:
        return self.is_authenticated and self.current_role == "admin"

    @rx.var(cache=True)
    def is_regular_user(self) -> bool:
        return self.is_authenticated and self.current_role == "user"

    @rx.var(cache=True)
    def role_badge_text(self) -> str:
        if not self.is_authenticated:
            return "GUEST"
        return "ADMIN" if self.current_role == "admin" else "SHOPPER"

    @rx.var(cache=True)
    def user_initial(self) -> str:
        if self.current_full_name:
            return self.current_full_name[0].upper()
        return "N"

    def set_auth_tab(self, tab: str) -> None:
        self.auth_tab = tab
        self.auth_error = ""

    def set_login_identifier(self, val: str) -> None:
        self.login_identifier = val
        self.auth_error = ""

    def set_login_password(self, val: str) -> None:
        self.login_password = val
        self.auth_error = ""

    def set_reg_username(self, val: str) -> None:
        self.reg_username = val
        self.auth_error = ""

    def set_reg_email(self, val: str) -> None:
        self.reg_email = val
        self.auth_error = ""

    def set_reg_full_name(self, val: str) -> None:
        self.reg_full_name = val
        self.auth_error = ""

    def set_reg_password(self, val: str) -> None:
        self.reg_password = val
        self.auth_error = ""

    # Admin Sign-Up & PIN Setters
    def set_admin_pin_input(self, val: str) -> None:
        self.admin_pin_input = val
        self.admin_pin_error = ""

    def set_admin_reg_username(self, val: str) -> None:
        self.admin_reg_username = val
        self.auth_error = ""

    def set_admin_reg_email(self, val: str) -> None:
        self.admin_reg_email = val
        self.auth_error = ""

    def set_admin_reg_full_name(self, val: str) -> None:
        self.admin_reg_full_name = val
        self.auth_error = ""

    def set_admin_reg_password(self, val: str) -> None:
        self.admin_reg_password = val
        self.auth_error = ""

    def set_onboarding_location_input(self, val: str) -> None:
        self.onboarding_location_input = val
        self.onboarding_error = ""

    def set_show_onboarding_modal(self, val: bool) -> None:
        # Keep modal open if user has not entered a delivery location yet
        if not val and not self.current_delivery_location.strip():
            self.onboarding_error = "Please set your delivery location to continue shopping."
            return
        self.show_onboarding_modal = val

    def open_onboarding_modal(self) -> None:
        self.onboarding_location_input = self.current_delivery_location
        self.onboarding_payment_method = "Cash on Delivery (COD)"
        self.onboarding_error = ""
        self.show_onboarding_modal = True

    def request_browser_location(self):
        """Trigger browser geolocation permission prompt and detect user's current address."""
        self.is_detecting_location = True
        self.onboarding_error = ""
        yield
        yield rx.call_script(
            "window.detectUserBrowserLocation()",
            callback=AuthState.receive_browser_location,
        )

    async def receive_browser_location(self, result: str):
        """Receive detected address or permission denial from browser geolocation API."""
        self.is_detecting_location = False
        raw = str(result or "").strip()
        if raw.startswith("OK|"):
            detected_addr = raw[3:].strip()
            self.onboarding_location_input = detected_addr
            self.current_delivery_location = detected_addr
            self.onboarding_error = ""

            from it_elective_project.state.cart_state import CartState

            cart = await self.get_state(CartState)
            cart.delivery_location = detected_addr

            if self.current_user_id:
                await asyncio.to_thread(
                    save_user_onboarding_in_db,
                    self.current_user_id,
                    detected_addr,
                    "Cash on Delivery (COD)",
                )
                broadcast_live_update(
                    user_id=self.current_user_id,
                    delivery_location=detected_addr,
                    scope_user_id=self.current_user_id,
                )
            return rx.toast.success(f"Location applied: {detected_addr}")

        err_msg = (
            raw[4:].strip()
            if raw.startswith("ERR|")
            else "Location permission denied. Please allow location access or enter your address."
        )
        self.onboarding_error = err_msg
        return rx.toast.error(err_msg)

    async def save_onboarding_profile(self, form_data: dict[str, str] | None = None):
        """Save user's onboarding delivery location and Cash on Delivery (COD) payment method."""
        if self.is_saving_onboarding:
            return
        if isinstance(form_data, dict) and "onboarding_location_input" in form_data:
            self.onboarding_location_input = str(form_data.get("onboarding_location_input") or "")

        loc = " ".join(self.onboarding_location_input.strip().split())
        if len(loc) < 5 or sum(1 for c in loc if c.isalpha()) < 3:
            self.onboarding_error = (
                "Please enter a complete delivery address (at least 5 characters with street/city)."
            )
            yield rx.toast.error(self.onboarding_error)
            return

        self.is_saving_onboarding = True
        self.onboarding_error = ""
        yield

        ok, msg = await asyncio.to_thread(
            save_user_onboarding_in_db,
            self.current_user_id,
            loc,
            "Cash on Delivery (COD)",
        )
        self.current_delivery_location = loc
        self.current_payment_method = "Cash on Delivery (COD)"
        self.onboarding_completed = True
        self.is_saving_onboarding = False
        self.show_onboarding_modal = False

        # Also sync into CartState and broadcast to any other open tabs of this shopper
        from it_elective_project.state.cart_state import CartState

        cart = await self.get_state(CartState)
        cart.delivery_location = loc
        cart.payment_method = "Cash on Delivery (COD)"
        if self.current_user_id:
            broadcast_live_update(
                user_id=self.current_user_id,
                delivery_location=loc,
                scope_user_id=self.current_user_id,
            )

        yield rx.toast.success(msg if ok else "Delivery location & Cash on Delivery saved!")

    def reset_admin_signup_gate(self) -> None:
        """Reset PIN gate whenever /admin-signup is opened so PIN 12345 is always required."""
        self.admin_pin_input = ""
        self.admin_pin_unlocked = False
        self.admin_pin_error = ""
        self.auth_error = ""
        self.admin_reg_username = ""
        self.admin_reg_email = ""
        self.admin_reg_full_name = ""
        self.admin_reg_password = ""

    def toggle_login_password(self) -> None:
        self.show_login_password = not self.show_login_password

    def toggle_reg_password(self) -> None:
        self.show_reg_password = not self.show_reg_password

    def toggle_admin_reg_password(self) -> None:
        self.show_admin_reg_password = not self.show_admin_reg_password

    def _client_key(self) -> str:
        """Identify the caller by client IP (or session token) for brute-force & spam rate limits."""
        try:
            xff = str(getattr(self.router.headers, "x_forwarded_for", "") or "").strip()
            if xff:
                first = xff.split(",")[0].strip()
                if first:
                    return f"ip:{first[:64]}"
        except Exception:
            pass
        try:
            cip = str(getattr(self.router.session, "client_ip", "") or "").strip()
            if cip:
                return f"ip:{cip[:64]}"
            tok = str(getattr(self.router.session, "client_token", "") or "").strip()
            if tok:
                return f"tok:{tok[:64]}"
        except Exception:
            pass
        return "ip:unknown"

    async def verify_admin_pin(self, form_data: dict[str, str] | None = None):
        """Verify Admin Sign-Up PIN with brute-force lockout protection."""
        if isinstance(form_data, dict) and "admin_pin_input" in form_data:
            self.admin_pin_input = str(form_data.get("admin_pin_input") or "")

        client_key = self._client_key()
        allowed, retry_secs = ADMIN_PIN_FAILURE_LIMITER.check(client_key)
        if not allowed:
            wait_str = format_retry_duration(retry_secs)
            self.admin_pin_unlocked = False
            self.admin_pin_error = f"Too many failed PIN attempts. Try again in {wait_str}."
            return rx.toast.error(self.admin_pin_error)

        ok, msg = await asyncio.to_thread(verify_admin_pin_in_db, self.admin_pin_input)
        if ok:
            ADMIN_PIN_FAILURE_LIMITER.reset(client_key)
            self.admin_pin_unlocked = True
            self.admin_pin_error = ""
            self.admin_pin_input = ""
            return rx.toast.success(msg)

        _, lock_secs = ADMIN_PIN_FAILURE_LIMITER.record(client_key)
        self.admin_pin_unlocked = False
        if lock_secs > 0:
            self.admin_pin_error = (
                f"Too many failed PIN attempts. Locked for {format_retry_duration(lock_secs)}."
            )
        else:
            self.admin_pin_error = msg
        return rx.toast.error(self.admin_pin_error)

    def _apply_authenticated_user(
        self,
        user: UserRecord,
        token: str,
        expires_at: str,
        created_at: str,
    ) -> None:
        self.session_token = token
        self.current_user_id = user["id"]
        self.current_username = user["username"]
        self.current_full_name = user["full_name"]
        self.current_email = user["email"]
        self.current_role = user["role"]
        self.current_delivery_location = user.get("delivery_location", "")
        self.current_payment_method = "Cash on Delivery (COD)"
        self.onboarding_completed = bool(
            user.get("onboarding_completed", False) or bool(self.current_delivery_location.strip())
        )
        self.onboarding_location_input = self.current_delivery_location
        self.session_expires_at = expires_at
        self.session_created_at = created_at
        self.is_authenticated = True
        self.auth_resolved = True
        self.is_checking_session = False
        self.auth_error = ""

    def _clear_auth_state(self) -> None:
        self.session_token = ""
        self.current_user_id = ""
        self.current_username = ""
        self.current_full_name = ""
        self.current_email = ""
        self.current_role = ""
        self.current_delivery_location = ""
        self.current_payment_method = "Cash on Delivery (COD)"
        self.onboarding_completed = False
        self.show_onboarding_modal = False
        self.session_expires_at = ""
        self.session_created_at = ""
        self.is_authenticated = False
        self.auth_resolved = True
        self.is_checking_session = False
        self.is_logging_out = False

    def verify_session_from_storage(self) -> bool:
        if not self.session_token:
            self._clear_auth_state()
            return False

        sess_rec, user_rec = validate_session_token(self.session_token)
        if not sess_rec or not user_rec:
            self._clear_auth_state()
            return False

        self._apply_authenticated_user(
            user=user_rec,
            token=sess_rec["token"],
            expires_at=sess_rec["expires_at"],
            created_at=sess_rec["created_at"],
        )
        return True

    def handle_login(self, form_data: dict[str, str] | None = None):
        if self.is_submitting:
            return
        if isinstance(form_data, dict):
            if "login_identifier" in form_data:
                self.login_identifier = str(form_data.get("login_identifier") or "")
            if "login_password" in form_data:
                self.login_password = str(form_data.get("login_password") or "")

        client_key = self._client_key()
        _, norm_id = sanitize_login_identifier(self.login_identifier)
        id_key = f"id:{norm_id}" if norm_id else ""

        ip_ok, ip_retry = LOGIN_FAILURE_LIMITER.check(client_key)
        id_ok, id_retry = LOGIN_FAILURE_LIMITER.check(id_key) if id_key else (True, 0)
        if not ip_ok or not id_ok:
            wait_str = format_retry_duration(max(ip_retry, id_retry))
            self.auth_error = f"Too many failed login attempts. Try again in {wait_str}."
            yield rx.toast.error(self.auth_error)
            return

        self.is_submitting = True
        self.auth_error = ""
        yield

        user, message = authenticate_user(self.login_identifier, self.login_password)
        if not user:
            _, lock_ip = LOGIN_FAILURE_LIMITER.record(client_key)
            lock_id = 0
            if id_key:
                _, lock_id = LOGIN_FAILURE_LIMITER.record(id_key)
            self.is_submitting = False
            lock_secs = max(lock_ip, lock_id)
            if lock_secs > 0:
                self.auth_error = (
                    f"Too many failed login attempts. Try again in {format_retry_duration(lock_secs)}."
                )
            else:
                self.auth_error = message
            yield rx.toast.error(self.auth_error)
            return

        if id_key:
            LOGIN_FAILURE_LIMITER.reset(id_key)
        LOGIN_FAILURE_LIMITER.reset(client_key)

        session_rec = create_session_token(user)
        if not session_rec:
            self.is_submitting = False
            self.auth_error = "Could not start session."
            yield rx.toast.error(self.auth_error)
            return

        self._apply_authenticated_user(
            user=user,
            token=session_rec["token"],
            expires_at=session_rec["expires_at"],
            created_at=session_rec["created_at"],
        )
        self.login_password = ""
        self.is_submitting = False

        if user["role"] == "user" and not self.current_delivery_location.strip():
            self.show_onboarding_modal = True

        target_route = "/admin" if user["role"] == "admin" else "/shop"
        yield [
            rx.toast.success(f"Welcome, {user['full_name']}!"),
            rx.redirect(target_route),
        ]

    def handle_register(self, form_data: dict[str, str] | None = None):
        """Register a standard shopper account (role is strictly 'user') and launch New User Onboarding."""
        if self.is_submitting:
            return
        if isinstance(form_data, dict):
            if "reg_username" in form_data:
                self.reg_username = str(form_data.get("reg_username") or "")
            if "reg_full_name" in form_data:
                self.reg_full_name = str(form_data.get("reg_full_name") or "")
            if "reg_email" in form_data:
                self.reg_email = str(form_data.get("reg_email") or "")
            if "reg_password" in form_data:
                self.reg_password = str(form_data.get("reg_password") or "")

        validation_err = validate_registration_inputs(
            username=self.reg_username,
            full_name=self.reg_full_name,
            email=self.reg_email,
            password=self.reg_password,
        )
        if validation_err:
            self.auth_error = validation_err
            self.is_submitting = False
            yield rx.toast.error(validation_err)
            return

        reg_ok, reg_retry = REGISTER_RATE_LIMITER.hit(self._client_key())
        if not reg_ok:
            wait_str = format_retry_duration(reg_retry)
            self.auth_error = f"Too many sign-up attempts. Try again in {wait_str}."
            self.is_submitting = False
            yield rx.toast.error(self.auth_error)
            return

        self.is_submitting = True
        self.auth_error = ""
        yield

        user, message = register_user(
            username=self.reg_username,
            email=self.reg_email,
            full_name=self.reg_full_name,
            password=self.reg_password,
            role="user",
        )
        if not user:
            self.is_submitting = False
            self.auth_error = message
            yield rx.toast.error(message)
            return

        session_rec = create_session_token(user)
        if not session_rec:
            self.is_submitting = False
            self.auth_error = "Session initialization failed."
            yield rx.toast.warning(self.auth_error)
            return

        self._apply_authenticated_user(
            user=user,
            token=session_rec["token"],
            expires_at=session_rec["expires_at"],
            created_at=session_rec["created_at"],
        )
        self.reg_username = ""
        self.reg_email = ""
        self.reg_full_name = ""
        self.reg_password = ""
        self.is_submitting = False

        # Trigger New User Onboarding modal for Delivery Location & Cash on Delivery setup
        self.onboarding_location_input = ""
        self.onboarding_payment_method = "Cash on Delivery (COD)"
        self.show_onboarding_modal = True

        yield [
            rx.toast.success("Account created! Complete your delivery & COD setup."),
            rx.redirect("/shop"),
        ]

    def handle_admin_register(self, form_data: dict[str, str] | None = None):
        """Register an administrator account (requires unlocked PIN 12345)."""
        if self.is_submitting:
            return
        if not self.admin_pin_unlocked:
            yield rx.toast.error("PIN verification required.")
            return
        if isinstance(form_data, dict):
            if "admin_reg_username" in form_data:
                self.admin_reg_username = str(form_data.get("admin_reg_username") or "")
            if "admin_reg_full_name" in form_data:
                self.admin_reg_full_name = str(form_data.get("admin_reg_full_name") or "")
            if "admin_reg_email" in form_data:
                self.admin_reg_email = str(form_data.get("admin_reg_email") or "")
            if "admin_reg_password" in form_data:
                self.admin_reg_password = str(form_data.get("admin_reg_password") or "")

        validation_err = validate_registration_inputs(
            username=self.admin_reg_username,
            full_name=self.admin_reg_full_name,
            email=self.admin_reg_email,
            password=self.admin_reg_password,
        )
        if validation_err:
            self.auth_error = validation_err
            self.is_submitting = False
            yield rx.toast.error(validation_err)
            return

        reg_ok, reg_retry = REGISTER_RATE_LIMITER.hit(self._client_key())
        if not reg_ok:
            wait_str = format_retry_duration(reg_retry)
            self.auth_error = f"Too many sign-up attempts. Try again in {wait_str}."
            self.is_submitting = False
            yield rx.toast.error(self.auth_error)
            return

        self.is_submitting = True
        self.auth_error = ""
        yield

        user, message = register_user(
            username=self.admin_reg_username,
            email=self.admin_reg_email,
            full_name=self.admin_reg_full_name,
            password=self.admin_reg_password,
            role="admin",
        )
        if not user:
            self.is_submitting = False
            self.auth_error = message
            yield rx.toast.error(message)
            return

        session_rec = create_session_token(user)
        if not session_rec:
            self.is_submitting = False
            self.auth_error = "Session initialization failed."
            yield rx.toast.warning(self.auth_error)
            return

        self._apply_authenticated_user(
            user=user,
            token=session_rec["token"],
            expires_at=session_rec["expires_at"],
            created_at=session_rec["created_at"],
        )
        self.reset_admin_signup_gate()
        self.is_submitting = False

        yield [
            rx.toast.success("Admin account created!"),
            rx.redirect("/admin"),
        ]

    async def handle_logout(self):
        self.is_logging_out = True
        yield
        token_to_revoke = self.session_token
        if token_to_revoke:
            await asyncio.to_thread(revoke_session_token, token_to_revoke)
        from it_elective_project.state.cart_state import CartState

        cart = await self.get_state(CartState)
        cart.reset_cart_session()
        self._clear_auth_state()
        yield [
            rx.toast.info("Signed out"),
            rx.redirect("/login"),
        ]

    def guard_login_page(self) -> list[rx.event.EventSpec]:
        if self.verify_session_from_storage():
            dest = "/admin" if self.current_role == "admin" else "/shop"
            return [rx.redirect(dest)]
        return []

    def guard_admin_route(self) -> list[rx.event.EventSpec]:
        if not self.verify_session_from_storage():
            return [
                rx.toast.error("Please log in first."),
                rx.redirect("/login"),
            ]
        if self.current_role != "admin":
            return [
                rx.toast.error("Admin access required."),
                rx.redirect("/shop"),
            ]
        return []

    def guard_user_route(self) -> list[rx.event.EventSpec]:
        if not self.verify_session_from_storage():
            return [
                rx.toast.error("Please log in to shop."),
                rx.redirect("/login"),
            ]
        if self.current_role != "user":
            return [
                rx.toast.info("Admin accounts are directed to the Admin Dashboard."),
                rx.redirect("/admin"),
            ]
        if not self.current_delivery_location.strip():
            self.show_onboarding_modal = True
        return []
