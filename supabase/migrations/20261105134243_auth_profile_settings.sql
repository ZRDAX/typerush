-- Supabase Auth owns credentials. Keep old local hashes intact for the
-- separately planned account migration, but allow new Auth-backed profiles
-- to omit password_hash.
BEGIN;

ALTER TABLE public.users
    ALTER COLUMN password_hash DROP NOT NULL;

GRANT USAGE ON SCHEMA public TO anon, authenticated;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'users', 'auth_identities', 'user_settings', 'typing_texts', 'seasons',
        'matches', 'match_participants', 'player_ratings', 'rating_history',
        'user_statistics', 'achievements', 'user_achievements',
        'daily_challenges', 'user_challenges', 'leaderboard_snapshots'
    ] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', table_name);
    END LOOP;
END $$;

-- User-owned profile. Email is readable only for the user's own row, and
-- auth credentials/status fields are never exposed to the Data API.
GRANT SELECT (id, username, email, display_name, avatar_url, created_at, updated_at, is_active)
    ON public.users TO authenticated;
GRANT INSERT (id, username, email, display_name)
    ON public.users TO authenticated;
GRANT UPDATE (username, display_name, avatar_url)
    ON public.users TO authenticated;

CREATE POLICY users_select_self ON public.users
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = id);

CREATE POLICY users_insert_self ON public.users
    FOR INSERT TO authenticated
    WITH CHECK (
        (SELECT auth.uid()) = id
        AND email = ((SELECT auth.jwt()) ->> 'email')
    );

CREATE POLICY users_update_self ON public.users
    FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = id)
    WITH CHECK ((SELECT auth.uid()) = id);

-- The existing users trigger creates these companion rows for new profiles.
GRANT SELECT, UPDATE ON public.user_settings TO authenticated;
GRANT INSERT (user_id) ON public.user_settings TO authenticated;
CREATE POLICY user_settings_select_self ON public.user_settings
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);
CREATE POLICY user_settings_insert_self ON public.user_settings
    FOR INSERT TO authenticated
    WITH CHECK ((SELECT auth.uid()) = user_id);
CREATE POLICY user_settings_update_self ON public.user_settings
    FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

GRANT SELECT ON public.user_statistics TO authenticated;
GRANT INSERT (user_id) ON public.user_statistics TO authenticated;
CREATE POLICY user_statistics_select_self ON public.user_statistics
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);
CREATE POLICY user_statistics_insert_self ON public.user_statistics
    FOR INSERT TO authenticated
    WITH CHECK ((SELECT auth.uid()) = user_id);

GRANT SELECT ON public.player_ratings TO authenticated;
GRANT INSERT (user_id) ON public.player_ratings TO authenticated;
CREATE POLICY player_ratings_select_self ON public.player_ratings
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);
CREATE POLICY player_ratings_insert_self ON public.player_ratings
    FOR INSERT TO authenticated
    WITH CHECK ((SELECT auth.uid()) = user_id);

-- Public reference data is read-only. New Data API exposure is granted
-- explicitly instead of relying on project defaults.
GRANT SELECT ON public.typing_texts, public.seasons, public.achievements,
    public.daily_challenges TO anon, authenticated;
CREATE POLICY typing_texts_read_active ON public.typing_texts
    FOR SELECT TO anon, authenticated USING (is_active);
CREATE POLICY seasons_read_all ON public.seasons
    FOR SELECT TO anon, authenticated USING (true);
CREATE POLICY achievements_read_active ON public.achievements
    FOR SELECT TO anon, authenticated USING (is_active);
CREATE POLICY daily_challenges_read_all ON public.daily_challenges
    FOR SELECT TO anon, authenticated USING (true);

-- Competitive records are read-only from clients; all result and rating
-- writes remain backend-owned.
GRANT SELECT ON public.matches, public.match_participants, public.rating_history,
    public.user_achievements, public.user_challenges TO authenticated;
GRANT SELECT ON public.leaderboard_snapshots TO authenticated;

CREATE POLICY matches_read_participated ON public.matches
    FOR SELECT TO authenticated
    USING (
        created_by = (SELECT auth.uid())
        OR EXISTS (
            SELECT 1
            FROM public.match_participants AS participant
            WHERE participant.match_id = matches.id
              AND participant.user_id = (SELECT auth.uid())
        )
    );
CREATE POLICY match_participants_read_self ON public.match_participants
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);
CREATE POLICY rating_history_read_self ON public.rating_history
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);
CREATE POLICY user_achievements_read_self ON public.user_achievements
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);
CREATE POLICY user_challenges_read_self ON public.user_challenges
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);
CREATE POLICY leaderboard_read_all ON public.leaderboard_snapshots
    FOR SELECT TO authenticated USING (true);

-- These tables remain denied to anon/authenticated by default, including
-- auth_identities. The trigger function is SECURITY INVOKER and has no
-- PostgREST-callable arguments.

COMMIT;
