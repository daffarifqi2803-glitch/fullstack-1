-- Run this in Supabase Dashboard -> SQL Editor
-- Matches your existing public.articles table (id, title, content, tags text[], status, created_at)
-- and adds optional metadata columns + GIN index + RLS policies.

ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS summary TEXT;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS author_name TEXT NOT NULL DEFAULT 'Alex Rivera';
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE public.articles ALTER COLUMN tags SET DEFAULT '{}';

CREATE INDEX IF NOT EXISTS idx_articles_status ON public.articles(status);
CREATE INDEX IF NOT EXISTS idx_articles_tags ON public.articles USING GIN (tags);

-- Keep Row Level Security (RLS) enabled
ALTER TABLE public.articles ENABLE ROW LEVEL SECURITY;

-- Readers (anon / unauthenticated): can only read published articles
DROP POLICY IF EXISTS "Public can read published articles" ON public.articles;
CREATE POLICY "Public can read published articles"
    ON public.articles FOR SELECT
    TO anon, authenticated
    USING (status = 'published');

-- Authenticated Editors: can read all (including drafts) and write articles
DROP POLICY IF EXISTS "Authenticated editors can read all articles" ON public.articles;
CREATE POLICY "Authenticated editors can read all articles"
    ON public.articles FOR SELECT
    TO authenticated
    USING (true);

DROP POLICY IF EXISTS "Authenticated editors can insert articles" ON public.articles;
CREATE POLICY "Authenticated editors can insert articles"
    ON public.articles FOR INSERT
    TO authenticated
    WITH CHECK (true);

DROP POLICY IF EXISTS "Authenticated editors can update articles" ON public.articles;
CREATE POLICY "Authenticated editors can update articles"
    ON public.articles FOR UPDATE
    TO authenticated
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS "Authenticated editors can delete articles" ON public.articles;
CREATE POLICY "Authenticated editors can delete articles"
    ON public.articles FOR DELETE
    TO authenticated
    USING (true);
