BEGIN;

CREATE TABLE public.solo_sessions (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    text_id UUID REFERENCES public.typing_texts(id) ON DELETE SET NULL,
    text_title TEXT,
    language VARCHAR(10) NOT NULL,
    difficulty text_difficulty NOT NULL,
    net_wpm NUMERIC(7, 2) NOT NULL CHECK (net_wpm >= 0),
    raw_wpm NUMERIC(7, 2) NOT NULL CHECK (raw_wpm >= 0),
    accuracy NUMERIC(5, 2) NOT NULL CHECK (accuracy BETWEEN 0 AND 100),
    elapsed_seconds NUMERIC(10, 3) NOT NULL CHECK (elapsed_seconds >= 0),
    errors INTEGER NOT NULL CHECK (errors >= 0),
    corrected_errors INTEGER NOT NULL CHECK (
        corrected_errors >= 0 AND corrected_errors <= errors
    ),
    characters_typed INTEGER NOT NULL CHECK (characters_typed >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX solo_sessions_user_created_idx
    ON public.solo_sessions (user_id, created_at DESC);
CREATE INDEX solo_sessions_text_id_idx
    ON public.solo_sessions (text_id)
    WHERE text_id IS NOT NULL;

ALTER TABLE public.solo_sessions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.solo_sessions FROM anon, authenticated;
GRANT SELECT ON TABLE public.solo_sessions TO authenticated;
GRANT INSERT (
    id,
    user_id,
    text_id,
    text_title,
    language,
    difficulty,
    net_wpm,
    raw_wpm,
    accuracy,
    elapsed_seconds,
    errors,
    corrected_errors,
    characters_typed
) ON TABLE public.solo_sessions TO authenticated;

CREATE POLICY solo_sessions_select_self
    ON public.solo_sessions
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);

CREATE POLICY solo_sessions_insert_self
    ON public.solo_sessions
    FOR INSERT TO authenticated
    WITH CHECK ((SELECT auth.uid()) = user_id);

COMMIT;
