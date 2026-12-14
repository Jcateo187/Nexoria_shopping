# Nexoria — Python Reflex Inventory & Order Management System

A full-stack **Python Reflex (`rx`)** web application integrated with **Supabase PostgREST** (`https://cyohbyjgwoprzdhxvmyo.supabase.co/rest/v1`), built to meet all **135 points** of the **Python Reflex Project Evaluation Rubric (Core + Lesson 7 & 8 Production Readiness)**.

---

## Complete System Flow & Rubric Coverage

1. **Authentication & Role Control (`/20 pts`)**
   - Role-based **Admin** (`admin`) and **User** (`user`) accounts persisted in Supabase (`public.users`), with Show/Hide password toggles and Enter-key submission.
   - **Database-Backed Admin Sign-Up PIN** stored in `public.app_settings` (`admin_signup_pin`), verified live on `/admin-signup` and updatable from the Admin Dashboard.
   - **Session Tokens** (`sess_...`) persisted in `public.sessions` (24-hour UTC expiry) and stored per-tab in `SessionStorage` so Admin and User roles can be tested side-by-side.
   - **Strict Route Guards**: `admin_route_guard` on `/admin` and `authenticated_route_guard` on `/shop` block unauthorized rendering with zero state leak, and logging out clears per-account cart/order state cleanly.

2. **Admin Inventory CRUD, Product Archive & Dynamic Stock Tagging (`/25 pts`)**
   - Complete **Create, Read, Update, Archive, Restore, and Permanent Delete** workflow via `public.inventory_items` with local image file upload and smart SKU auto-generation.
   - Inline quick-stock adjustment controls (`-1`, `+1`, `+10`) and one-click **CSV Export** for Inventory and Orders.
   - **Product Archive Tab**: Archiving removes products from the active warehouse KPIs, storefront, promo deals, and active shopper carts without losing order history; items can be restored anytime or permanently deleted.
   - **Dynamic Stock Tagging**:
     - **Out of Stock** (`stock == 0`) — Red badge
     - **Low Stock** (`0 < stock <= low_stock_threshold`) — Amber badge
     - **Optimal Stock** (`low_stock_threshold < stock < over_stock_threshold`) — Teal badge
     - **Over-Stock** (`stock >= over_stock_threshold`) — Purple badge

3. **User Storefront, Persistent Carts & COD Checkout (`/20 pts`)**
   - Responsive storefront (phone, tablet, laptop, desktop) with sticky search, category tabs, price/stock sorting, promo carousel, video deals, and clickable Product Detail modal.
   - **Persistent Unchecked-Out Carts (`public.user_cart_items`)**: Shoppers' carts persist across page reloads and re-logins, automatically syncing with live stock and pruning archived/sold-out items.
   - **Admin Active Carts Tracking**: Admin's **Active Carts** tab displays shoppers who have added items to their cart without checking out yet (shopper info, cart items, quantity, estimated total) and automatically removes them once they place an order.
   - **Atomic COD Checkout**: Validates live stock & active status, deducts stock (with automatic rollback on failure), creates `public.orders` + `public.order_items`, clears the saved cart, and displays an **Order Receipt Modal**.
   - **My Orders**: Visual 3-step progress tracker (`Placed → Preparing → Delivered`), status filter pills, clickable receipts, shopper cancellation while `Pending`, and one-click **Reorder**.

4. **Real-Time WebSocket Sync & Organized Order Lifecycle (`/15 pts`)**
   - Direct server-to-client WebSocket fan-out (`broadcast_live_update` in `state/sync_bus.py`) using Reflex's native `EventNamespace` & `app.modify_state` pushes exact field-level updates to all other open tabs in milliseconds (even after reconnects/reloads).
   - **Strict COD Order Flow**: `Pending → Processing → Completed (Finalized)` or `Cancelled` (auto-restoring stock), with `Cancelled → Pending` reopening validated against live stock & active status, Admin order search, order detail modal, and delete confirmation.
   - Accurate Admin KPIs separating **Collected Revenue (`Completed`)** from **Pending COD (`Pending + Processing`)**, with clickable KPI filter shortcuts.

5. **Reflex Code Architecture & UI/UX (`/20 pts`)**
   - Modular separation across `models.py`, `services/` (`supabase_client.py`, `security.py`, `observability.py`), `state/` (`auth_state.py`, `inventory_state.py`, `cart_state.py`, `sync_bus.py`), `components/` (`navbar.py`, `guards.py`, `badges.py`, `inventory_modals.py`, `skeletons.py`), and `pages/` (`login.py`, `admin_dashboard.py`, `user_shop.py`).
   - Radix skeleton loading across Cart, Catalog, Orders, KPIs, Active Carts, Trash, and Analytics, strict field-only live highlights, Trash bin soft-delete & restore, icon-only multi-select bulk actions, order timestamps (`NEW` badge + `Newest`/`Oldest` sorting), and Enter-key form submission.

6. **Part 2 — Real-Time Analytics & Streaming (`Lesson 7`, `/15 pts`)**
   - Admin **Analytics** tab with 4 reactive **`rx.recharts`** charts driven by live state data (`AreaChart` Daily COD Revenue, `BarChart` Stock by Category, `PieChart` Stock Health Distribution, and `BarChart` Orders by Fulfillment Status).
   - Non-blocking **`@rx.event(background=True)`** handler (`InventoryState.sync_analytics_background`) using `httpx.AsyncClient` (`fetch_dashboard_snapshot_async`) with **`async with self:`** state locking, re-entrancy protection, loading indicators, and error retry guards.

7. **Part 2 — Performance & State Optimization (`Lesson 7`, `/10 pts`)**
   - Modular substates (`AuthState`, `InventoryState`, `CartState`).
   - **Backend-only vars (`_`)** (`_analytics_refresh_running`, `_last_refresh_ts`, `_last_analytics_fetch_ms`, `_cart_mutation_version`, `_loaded_for_user_id`) excluded from WebSocket serialization.
   - **Cached computed vars (`@rx.var(cache=True)`)** across filtered tables, KPIs, pagination, cart totals, and Recharts datasets.
   - **Debounced search inputs (`rx.debounce_input`, 250ms)** on all Admin and Storefront search bars, plus persistent HTTP Keep-Alive pooling and single-request PostgREST embedded joins.

8. **Part 2 — Deployment, Security & Observability (`Lesson 8`, `/10 pts`)**
   - **Health Check Endpoint:** `GET /health` returns JSON uptime, WebSocket/HTTP metrics, and Redis/RLS status (`GET /health?deep=1` also probes live Supabase PostgREST latency).
   - **Structured JSON Logging:** `services/observability.py` logs HTTP requests, latency, background analytics syncs, and rate-limit/security events to stdout.
   - **Security Hardening:** PBKDF2-HMAC-SHA256 salted password hashing, SQL/PostgREST filter injection guards, case-insensitive unique username/email enforcement, login/PIN/signup/checkout rate limiters, per-IP ASGI anti-flood middleware (`HTTP 429` / `413`), security headers, and [`supabase_security_rls.sql`](supabase_security_rls.sql).
   - **Production Deployment:** Live HTTPS Render deployment via [`Dockerfile`](Dockerfile) + [`render.yaml`](render.yaml) **plus** self-hosted [`docker-compose.yml`](docker-compose.yml) (Reflex App + Redis 7 state store + Caddy 2 reverse proxy with automatic TLS) and [`.env.example`](.env.example).

---

## Quick Start

### 1. Apply Supabase Schema Update (for Persistent Carts & DB Admin PIN)
Run [`supabase_schema_update.sql`](supabase_schema_update.sql) in **Supabase Dashboard → SQL Editor**, or run:
```powershell
$env:SUPABASE_DB_PASSWORD="your_supabase_db_password"
python setup_supabase.py
```

### 2. Run the Reflex Web Application Locally
```powershell
python -m reflex run
```
Then open `http://localhost:3000` in your browser.

---

## Production Deployment

### Option A — Live Cloud Deployment on Render (All-in-One HTTPS)
This repository is deployed on Render via [`Dockerfile`](Dockerfile) and [`render.yaml`](render.yaml), pre-building the production frontend and serving both UI and WebSocket backend from a single HTTPS Render URL:

1. Go to **[Render Dashboard](https://dashboard.render.com)** and connect **`Jcateo187/Nexoria_shopping`**.
2. Render reads [`render.yaml`](render.yaml) (`region: singapore`, `plan: free`, `healthCheckPath: /health`) and builds [`Dockerfile`](Dockerfile) with built-in Docker `HEALTHCHECK`.
3. Configure optional production secrets in Render **Environment** (see [`.env.example`](.env.example)): `SUPABASE_SERVICE_ROLE_KEY`, `CORS_ALLOWED_ORIGINS`, `LOG_LEVEL`.
4. Live URL: **`https://nexoria-store.onrender.com`** (Health check: `https://nexoria-store.onrender.com/health`).

### Option B — Self-Hosted Docker Compose + Redis + Caddy Reverse Proxy (Automatic TLS)
1. Copy [`.env.example`](.env.example) to `.env` and set `NEXORIA_DOMAIN=store.yourdomain.com` (or keep `:80` for local testing) plus your Supabase keys.
2. Start the full 3-service production stack (Reflex App + Redis 7 state store + Caddy 2 HTTPS/WebSocket reverse proxy):
   ```powershell
   docker compose up -d --build
   ```
3. Verify health & database connectivity:
   ```powershell
   curl http://localhost/health
   curl "http://localhost/health?deep=1"
   ```
4. View structured JSON operational logs:
   ```powershell
   docker compose logs -f nexoria
   ```

### Demo Credentials
| Role | Username | Email | Password | Target Route |
| :--- | :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin@elective.edu` | `admin123` | `/admin` |
| **User** | `student` | `student@elective.edu` | `user123` | `/shop` |
| **User** | `jane` | `jane@elective.edu` | `jane123` | `/shop` |
