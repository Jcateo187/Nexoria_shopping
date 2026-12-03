# Nexoria — Python Reflex Inventory & Order Management System

A full-stack **Python Reflex (`rx`)** web application integrated with **Supabase PostgREST** (`https://cyohbyjgwoprzdhxvmyo.supabase.co/rest/v1`), built to meet all 100 points of the **Python Reflex Project Evaluation Rubric**.

---

## Core Architecture & Rubric Coverage

1. **Authentication & Role Control (`/20 pts`)**
   - Full **Admin** (`admin`) and **User** (`user`) roles stored in Supabase PostgREST (`public.users`).
   - **Session Tokens** (`sess_...`) generated cryptographically on login/registration, persisted in Supabase PostgREST (`public.sessions`) with 24-hour UTC expiration, and stored per-tab in browser `SessionStorage` so Admin and User sessions can be tested side-by-side.
   - **Strict Route Security**: `admin_route_guard` on `/admin` and `authenticated_route_guard` on `/shop` block unauthorized view rendering with zero flash/state leak, while `on_load` and server-side mutation guards verify the active session token against Supabase PostgREST.

2. **Admin Inventory CRUD & Dynamic Stock Tagging (`/25 pts`)**
   - Complete **Create, Read, Update, and Delete (CRUD)** operations via Supabase PostgREST (`public.inventory_items`).
   - Inline quick-stock adjustment controls (`-1`, `+1`, `+10`) and Active/Archived visibility toggle.
   - **Dynamic Stock Tagging** automatically classifies every item based on configurable thresholds:
     - **Out of Stock** (`stock == 0`) — Red badge
     - **Low Stock** (`0 < stock <= low_stock_threshold`) — Amber badge
     - **Optimal Stock** (`low_stock_threshold < stock < over_stock_threshold`) — Teal badge
     - **Over-Stock** (`stock >= over_stock_threshold`) — Purple badge

3. **User Cart & Checkout (`/20 pts`)**
   - Filterable product catalog showing live stock quantities and dynamic stock tags.
   - Interactive Shopping Cart with quantity steppers (`-1` / `+1` bounded by available stock), item removal, cart clear, and **live cost totals**.
   - **Order Checkout** validates live stock in Supabase PostgREST, decrements inventory stock atomically, records the order (`public.orders`) and line items (`public.order_items`), and resets cart state cleanly.

4. **Real-Time Sync & Stock Update (`/15 pts`)**
   - Cross-tab background synchronization (`InventoryState.start_realtime_sync`) automatically updates Admin stock quantities, dynamic stock tags, KPI metrics, and the Admin Order Management table within ~2 seconds of any user checkout—no manual page refresh required.
   - Admin order status transitions (`Pending` → `Processing` → `Completed` / `Cancelled`) automatically restore inventory stock if an order is cancelled.

5. **Reflex Code Architecture (`/10 pts`)**
   - Modular separation of concerns across `models.py`, `services/supabase_client.py`, `state/` (`auth_state.py`, `inventory_state.py`, `cart_state.py`, `sync_bus.py`), `components/` (`navbar.py`, `guards.py`, `badges.py`, `inventory_modals.py`), and `pages/` (`login.py`, `admin_dashboard.py`, `user_shop.py`).

---

## Quick Start

### 1. Provision / Verify Supabase Database & PostgREST Endpoints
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

## Production Deployment (Vercel Frontend + Persistent Reflex Backend)

Because **Python Reflex (`rx`)** runs a stateful Python backend over persistent **WebSockets (Socket.IO)** for real-time state, authentication, cart, checkout, and cross-tab sync, deploying with **Vercel** uses a split architecture:

### Step 1: Deploy the Reflex Python Backend (Render / Railway / Fly.io)
1. Push this repository to GitHub.
2. On **[Render](https://render.com)** (or Railway), create a **New Web Service** from your GitHub repo (`Nexoria_shopping`).
3. Render auto-detects [`render.yaml`](render.yaml) and [`Dockerfile`](Dockerfile) and runs the WebSocket-enabled Reflex backend.
4. Copy your live backend URL (for example: `https://nexoria-backend.onrender.com`).

### Step 2: Deploy the Frontend on Vercel
1. Go to **[Vercel](https://vercel.com)** → **Add New Project** → Import `Jcateo187/Nexoria_shopping`.
2. Add the Environment Variable:
   - `API_URL` = `https://nexoria-backend.onrender.com` *(your Step 1 backend URL, no trailing slash)*
3. Click **Deploy** — [`vercel.json`](vercel.json) automatically installs dependencies, exports the Reflex SPA (`reflex export --frontend-only --no-zip --no-ssr`), and serves `.web/build/client` with SPA route rewrites.

### Alternative: 1-Command Full-Stack Deployment on Reflex Cloud
```powershell
reflex login
reflex deploy
```

### Demo Credentials
| Role | Username | Email | Password | Target Route |
| :--- | :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin@elective.edu` | `admin123` | `/admin` |
| **User** | `student` | `student@elective.edu` | `user123` | `/shop` |
| **User** | `jane` | `jane@elective.edu` | `jane123` | `/shop` |
