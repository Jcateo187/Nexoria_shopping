-- Nexoria Supabase Schema Update
-- Run this once in Supabase Dashboard -> SQL Editor (or via `python setup_supabase.py`)
-- Adds persistent shopper carts (Active Carts tracking) and database-backed Admin Sign-Up PIN.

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

-- Soft-delete Trash Bin timestamps for products and orders
ALTER TABLE public.inventory_items ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ DEFAULT NULL;
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ DEFAULT NULL;

-- Strict case-insensitive uniqueness on usernames & emails (prevents duplicate accounts)
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_lower ON public.users (LOWER(username));
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON public.users (LOWER(email));

-- Grant PostgREST API access for anon & authenticated roles (matching existing app tables)
GRANT ALL ON TABLE public.app_settings TO anon, authenticated, service_role;
GRANT ALL ON TABLE public.user_cart_items TO anon, authenticated, service_role;
GRANT USAGE, SELECT ON SEQUENCE public.user_cart_items_id_seq TO anon, authenticated, service_role;

-- Refresh PostgREST schema cache immediately
NOTIFY pgrst, 'reload schema';
