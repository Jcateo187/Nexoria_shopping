-- Nexoria Production Database Security Lockdown (Row Level Security)
--
-- IMPORTANT — DO THIS IN ORDER SO YOUR APP NEVER LOSES ACCESS:
-- 1. In Supabase Dashboard -> Project Settings -> API, copy your `service_role` secret key.
-- 2. Add `SUPABASE_SERVICE_ROLE_KEY=<your_service_role_key>` to:
--      - Render Dashboard -> Environment Variables (and redeploy)
--      - Your local `.env` / shell environment (NEVER commit `.env` to GitHub!)
-- 3. Run `supabase_schema_update.sql` first if you haven't already.
-- 4. Run THIS file in Supabase Dashboard -> SQL Editor.
--
-- Result: Direct public/anon API calls using the publishable key are completely blocked
-- (cannot read users, sessions, orders, or tamper with inventory via curl), while the
-- Nexoria Python backend continues operating seamlessly with `SUPABASE_SERVICE_ROLE_KEY`.

-- Enforce case-insensitive unique usernames and emails at the database engine level
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_lower ON public.users (LOWER(username));
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON public.users (LOWER(email));

-- Enable Row Level Security on every application table
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.app_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.user_cart_items ENABLE ROW LEVEL SECURITY;

-- Revoke all direct public PostgREST access from anon & authenticated roles
REVOKE ALL ON TABLE public.users FROM anon, authenticated;
REVOKE ALL ON TABLE public.sessions FROM anon, authenticated;
REVOKE ALL ON TABLE public.inventory_items FROM anon, authenticated;
REVOKE ALL ON TABLE public.orders FROM anon, authenticated;
REVOKE ALL ON TABLE public.order_items FROM anon, authenticated;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_tables WHERE schemaname = 'public' AND tablename = 'app_settings') THEN
        REVOKE ALL ON TABLE public.app_settings FROM anon, authenticated;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_tables WHERE schemaname = 'public' AND tablename = 'user_cart_items') THEN
        REVOKE ALL ON TABLE public.user_cart_items FROM anon, authenticated;
    END IF;
END $$;

-- Reload PostgREST schema cache immediately
NOTIFY pgrst, 'reload schema';
