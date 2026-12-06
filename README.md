# Nexoria — Python Reflex Inventory & Order Management System

A full-stack **Python Reflex (`rx`)** web application integrated with **Supabase PostgREST** (`https://cyohbyjgwoprzdhxvmyo.supabase.co/rest/v1`), built to meet all 100 points of the **Python Reflex Project Evaluation Rubric**.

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
   - Modular separation across `models.py`, `services/supabase_client.py`, `state/` (`auth_state.py`, `inventory_state.py`, `cart_state.py`, `sync_bus.py`), `components/` (`navbar.py`, `guards.py`, `badges.py`, `inventory_modals.py`, `skeletons.py`), and `pages/` (`login.py`, `admin_dashboard.py`, `user_shop.py`).
   - Radix skeleton loading on initial fetches and load-more batches, strict field-only live highlights, and full Enter-key form submission.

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

## Production Deployment on Render (All-in-One Free HTTPS Hosting)

This repository includes an optimized single-port [`Dockerfile`](Dockerfile) and [`render.yaml`](render.yaml) that pre-builds the **Nexoria** production frontend during Docker build and serves **both the frontend UI and the Python WebSocket backend from a single HTTPS Render URL**:

1. Go to **[Render Dashboard](https://dashboard.render.com)** and sign in with GitHub.
2. Click **New +** → **Blueprint** (or **Web Service** → select **`Jcateo187/Nexoria_shopping`**).
3. Render reads [`render.yaml`](render.yaml) (`region: singapore`, `plan: free`, `healthCheckPath: /ping`) and builds [`Dockerfile`](Dockerfile).
4. Click **Apply / Deploy** and open your live **`https://nexoria-store.onrender.com`** URL.

### Demo Credentials
| Role | Username | Email | Password | Target Route |
| :--- | :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin@elective.edu` | `admin123` | `/admin` |
| **User** | `student` | `student@elective.edu` | `user123` | `/shop` |
| **User** | `jane` | `jane@elective.edu` | `jane123` | `/shop` |
