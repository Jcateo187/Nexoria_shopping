"""Supabase Database Schema & Seed Setup Script for Nexoria Inventory & Order System."""

import hashlib
import os
import psycopg2

DB_HOST = os.getenv("SUPABASE_DB_HOST", "aws-1-ap-southeast-1.pooler.supabase.com")
DB_PORT = int(os.getenv("SUPABASE_DB_PORT", "6543"))
DB_NAME = os.getenv("SUPABASE_DB_NAME", "postgres")
DB_USER = os.getenv("SUPABASE_DB_USER", "postgres.cyohbyjgwoprzdhxvmyo")
DB_PASS = os.getenv("SUPABASE_DB_PASSWORD", "")


def hash_password(password: str) -> str:
    salt = "it_elective_reflex_2026"
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


ADDITIONAL_ITEMS = [
    (
        "ELC-1003",
        "Sony WH-1000XM5 Wireless Noise Cancelling Headphones",
        "Electronics",
        "Industry-leading ANC with 30-hour battery life, multipoint Bluetooth, and crystal clear calls.",
        "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=600&q=80",
        18990.00,
        24,
        8,
        45,
        True,
    ),
    (
        "PER-2003",
        "Razer Viper V3 Pro Ultra-Lightweight Wireless Gaming Mouse",
        "Peripherals",
        "54g pro esports wireless mouse with Focus Pro 35K optical sensor and 8000Hz HyperPolling.",
        "https://images.unsplash.com/photo-1615663245857-ac93bb7c39e7?auto=format&fit=crop&w=600&q=80",
        8495.00,
        19,
        10,
        40,
        True,
    ),
    (
        "ACC-5003",
        "Elgato Stream Deck MK.2 15-Key Studio Controller",
        "Accessories",
        "Customizable LCD macro keys for live streaming, video editing, and creator workflows.",
        "https://images.unsplash.com/photo-1598550476439-6847785fcea6?auto=format&fit=crop&w=600&q=80",
        7950.00,
        14,
        6,
        35,
        True,
    ),
    (
        "ELC-1004",
        "iPad Air M2 11-inch Wi-Fi 256GB",
        "Electronics",
        "Liquid Retina display with Apple M2 chip, landscape 12MP Ultra Wide front camera, and Wi-Fi 6E.",
        "https://images.unsplash.com/photo-1544244015-0df4b3ffc6b0?auto=format&fit=crop&w=600&q=80",
        38990.00,
        11,
        5,
        30,
        True,
    ),
    (
        "PER-2004",
        "Shure MV7+ Podcast Dynamic USB/XLR Microphone",
        "Peripherals",
        "Hybrid USB-C and XLR dynamic microphone with LED touch mute panel and real-time denoiser.",
        "https://images.unsplash.com/photo-1590602847861-f357a9332bbc?auto=format&fit=crop&w=600&q=80",
        15490.00,
        9,
        10,
        35,
        True,
    ),
    (
        "STR-4003",
        "SanDisk Extreme Pro 512GB UHS-I SDXC Memory Card",
        "Storage",
        "Up to 200MB/s transfer speed for 4K UHD video recording and high-speed burst photography.",
        "https://images.unsplash.com/photo-1618410320928-25228d811631?auto=format&fit=crop&w=600&q=80",
        3650.00,
        64,
        15,
        50,
        True,
    ),
    (
        "NET-3003",
        "TP-Link Archer BE800 Tri-Band Wi-Fi 7 Router",
        "Networking",
        "BE19000 Wi-Fi 7 router with LED matrix screen, dual 10G ports, and 320MHz channels.",
        "https://images.unsplash.com/photo-1606904825846-647eb07f5be2?auto=format&fit=crop&w=600&q=80",
        24500.00,
        12,
        5,
        25,
        True,
    ),
    (
        "ACC-5004",
        "BenQ ScreenBar Halo LED Monitor Light Bar",
        "Accessories",
        "Asymmetrical optical design with wireless rotary controller and adjustable backlight.",
        "https://images.unsplash.com/photo-1527443154391-507e9dc6c5cc?auto=format&fit=crop&w=600&q=80",
        8990.00,
        28,
        8,
        45,
        True,
    ),
    (
        "ELC-1005",
        "DJI Osmo Pocket 3 Creator Combo",
        "Electronics",
        "1-inch CMOS pocket gimbal camera with 4K/120fps, 2-inch rotatable OLED screen, and wireless mic.",
        "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=600&q=80",
        34990.00,
        16,
        6,
        30,
        True,
    ),
    (
        "PER-2005",
        "LG UltraGear 27-inch 240Hz OLED Gaming Monitor",
        "Peripherals",
        "QHD 240Hz 0.03ms GtG OLED display with Anti-Glare Low Reflection and HDMI 2.1.",
        "https://images.unsplash.com/photo-1551645120-d70bfe84c826?auto=format&fit=crop&w=600&q=80",
        42990.00,
        15,
        5,
        25,
        True,
    ),
]


def setup_database() -> None:
    if not DB_PASS:
        raise RuntimeError(
            "SUPABASE_DB_PASSWORD environment variable is not set. "
            "Set it before running setup_supabase.py."
        )
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )
    conn.autocommit = True
    cur = conn.cursor()

    for sku, name, cat, desc, img, price, stock, low_th, over_th, active in ADDITIONAL_ITEMS:
        cur.execute(
            """
            INSERT INTO public.inventory_items
                (sku, name, category, description, image_url, price, stock, low_stock_threshold, over_stock_threshold, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (sku) DO UPDATE SET image_url = EXCLUDED.image_url;
            """,
            (sku, name, cat, desc, img, price, stock, low_th, over_th, active),
        )

    # Ensure order_items.item_id allows NULL and uses ON DELETE SET NULL so deleting an inventory item never fails
    cur.execute(
        """
        ALTER TABLE public.order_items ALTER COLUMN item_id DROP NOT NULL;
        ALTER TABLE public.order_items DROP CONSTRAINT IF EXISTS order_items_item_id_fkey;
        ALTER TABLE public.order_items
            ADD CONSTRAINT order_items_item_id_fkey
            FOREIGN KEY (item_id) REFERENCES public.inventory_items(id)
            ON DELETE SET NULL;

        ALTER TABLE public.users ADD COLUMN IF NOT EXISTS delivery_location TEXT DEFAULT '';
        ALTER TABLE public.users ADD COLUMN IF NOT EXISTS payment_method TEXT DEFAULT 'Cash on Delivery (COD)';
        ALTER TABLE public.users ADD COLUMN IF NOT EXISTS onboarding_completed BOOLEAN DEFAULT FALSE;

        ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS delivery_location TEXT DEFAULT '';
        ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS payment_method TEXT DEFAULT 'Cash on Delivery (COD)';
        ALTER TABLE public.inventory_items ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ DEFAULT NULL;
        ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ DEFAULT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_lower ON public.users (LOWER(username));
        CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON public.users (LOWER(email));

        CREATE TABLE IF NOT EXISTS public.app_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL,
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );
        INSERT INTO public.app_settings (setting_key, setting_value)
        VALUES ('admin_signup_pin', '12345')
        ON CONFLICT (setting_key) DO NOTHING;

        CREATE TABLE IF NOT EXISTS public.user_cart_items (
            id SERIAL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
            item_id INTEGER NOT NULL REFERENCES public.inventory_items(id) ON DELETE CASCADE,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE (user_id, item_id)
        );
        CREATE INDEX IF NOT EXISTS idx_user_cart_items_user_id ON public.user_cart_items(user_id);

        GRANT ALL ON TABLE public.app_settings TO anon, authenticated, service_role;
        GRANT ALL ON TABLE public.user_cart_items TO anon, authenticated, service_role;
        GRANT USAGE, SELECT ON SEQUENCE public.user_cart_items_id_seq TO anon, authenticated, service_role;
        """
    )

    cur.execute("NOTIFY pgrst, 'reload schema';")
    cur.execute("SELECT COUNT(*) FROM public.inventory_items;")
    print("Total inventory items in Supabase:", cur.fetchone()[0])
    conn.close()


if __name__ == "__main__":
    setup_database()
