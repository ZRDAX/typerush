-- Corridas online no histórico e no ranking.
-- Reaproveita as tabelas do modelo original: uma linha em ``matches`` por sala
-- (salas são de uso único) e uma linha em ``match_participants`` por jogador.
-- Quem grava é o servidor da corrida, com o token de cada jogador, por esta
-- função: ela confere se o jogador estava na sala e aceita um resultado só por
-- jogador e sala.
BEGIN;

ALTER TABLE public.matches
    ADD COLUMN IF NOT EXISTS room_id UUID UNIQUE REFERENCES public.rooms(id) ON DELETE SET NULL;

ALTER TABLE public.match_participants
    ADD COLUMN IF NOT EXISTS progress NUMERIC(5, 2)
        CHECK (progress IS NULL OR progress BETWEEN 0 AND 100);

CREATE OR REPLACE FUNCTION app_private.race_record_result(
    p_room_id UUID,
    p_placement SMALLINT,
    p_completed BOOLEAN,
    p_progress NUMERIC,
    p_wpm NUMERIC,
    p_raw_wpm NUMERIC,
    p_accuracy NUMERIC,
    p_errors INTEGER,
    p_characters_typed INTEGER,
    p_elapsed_seconds NUMERIC
)
RETURNS VOID
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
    v_room public.rooms%ROWTYPE;
    v_match UUID;
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    SELECT * INTO v_room FROM public.rooms AS room WHERE room.id = p_room_id;
    IF NOT FOUND OR v_room.status NOT IN ('starting', 'in_game') THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_not_found';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.room_members AS member
        WHERE member.room_id = p_room_id AND member.user_id = v_user
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'room_membership_required';
    END IF;
    IF p_placement IS NULL OR p_placement NOT BETWEEN 1 AND 8
       OR p_progress IS NULL OR p_progress NOT BETWEEN 0 AND 100
       OR p_accuracy IS NULL OR p_accuracy NOT BETWEEN 0 AND 100
       OR p_wpm IS NULL OR p_wpm < 0 OR p_raw_wpm IS NULL OR p_raw_wpm < 0
       OR p_errors IS NULL OR p_errors < 0
       OR p_characters_typed IS NULL OR p_characters_typed < 0
       OR p_elapsed_seconds IS NULL OR p_elapsed_seconds < 0 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_race_result';
    END IF;

    -- A primeira gravação da sala cria a partida; as outras só a encontram.
    INSERT INTO public.matches (
        room_id, room_code, mode, status, language, difficulty, max_players,
        created_by, started_at, ended_at, created_source
    )
    VALUES (
        v_room.id,
        v_room.code,
        CASE WHEN v_room.is_private THEN 'private' ELSE 'public' END::public.match_mode,
        'completed',
        'pt-BR',
        v_room.difficulty,
        v_room.max_players,
        v_room.host_user_id,
        NOW() - make_interval(secs => p_elapsed_seconds::DOUBLE PRECISION),
        NOW(),
        'desktop'
    )
    ON CONFLICT (room_id) DO NOTHING;
    SELECT match.id INTO v_match FROM public.matches AS match WHERE match.room_id = v_room.id;

    INSERT INTO public.match_participants (
        match_id, user_id, placement, wpm, raw_wpm, accuracy, errors, characters_typed,
        finish_time_ms, is_winner, finished_at, progress
    )
    VALUES (
        v_match,
        v_user,
        p_placement,
        round(p_wpm, 2),
        round(p_raw_wpm, 2),
        round(p_accuracy, 2),
        p_errors,
        p_characters_typed,
        CASE WHEN p_completed THEN round(p_elapsed_seconds * 1000)::INTEGER END,
        p_placement = 1,
        CASE WHEN p_completed THEN NOW() END,
        round(p_progress, 2)
    )
    ON CONFLICT (match_id, user_id) DO NOTHING;
END;
$$;

REVOKE ALL ON FUNCTION app_private.race_record_result(
    UUID, SMALLINT, BOOLEAN, NUMERIC, NUMERIC, NUMERIC, NUMERIC, INTEGER, INTEGER, NUMERIC
) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION app_private.race_record_result(
    UUID, SMALLINT, BOOLEAN, NUMERIC, NUMERIC, NUMERIC, NUMERIC, INTEGER, INTEGER, NUMERIC
) TO authenticated;

-- Ranking: treinos solo + corridas online. Uma corrida conta para o WPM quando o
-- jogador digitou pelo menos metade do texto; vitórias contam sempre.
DROP FUNCTION IF EXISTS app_private.leaderboard(TEXT, TEXT, INTEGER);

CREATE FUNCTION app_private.leaderboard(
    p_period TEXT DEFAULT 'all',
    p_difficulty TEXT DEFAULT NULL,
    p_limit INTEGER DEFAULT 50
)
RETURNS TABLE (
    rank BIGINT,
    username TEXT,
    display_name TEXT,
    best_wpm NUMERIC,
    avg_wpm NUMERIC,
    avg_accuracy NUMERIC,
    sessions BIGINT,
    races BIGINT,
    wins BIGINT,
    is_self BOOLEAN
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    WITH results AS (
        SELECT s.user_id, s.net_wpm AS wpm, s.accuracy, FALSE AS is_race,
               FALSE AS won, TRUE AS counts_for_wpm, s.created_at AS played_at,
               s.difficulty::TEXT AS difficulty
        FROM public.solo_sessions AS s
        UNION ALL
        SELECT p.user_id, p.wpm, p.accuracy, TRUE, p.is_winner,
               COALESCE(p.progress, 0) >= 50, m.ended_at, m.difficulty::TEXT
        FROM public.match_participants AS p
        JOIN public.matches AS m ON m.id = p.match_id AND m.room_id IS NOT NULL
        WHERE p.wpm IS NOT NULL AND p.accuracy IS NOT NULL
    ),
    filtered AS (
        SELECT r.*
        FROM results AS r
        WHERE (p_difficulty IS NULL OR r.difficulty = p_difficulty)
          AND CASE p_period
                WHEN 'day' THEN r.played_at >= NOW() - INTERVAL '1 day'
                WHEN 'week' THEN r.played_at >= NOW() - INTERVAL '7 days'
                ELSE TRUE
              END
    ),
    per_player AS (
        SELECT
            f.user_id,
            MAX(f.wpm) FILTER (WHERE f.counts_for_wpm) AS best_wpm,
            ROUND(AVG(f.wpm) FILTER (WHERE f.counts_for_wpm), 1) AS avg_wpm,
            ROUND(AVG(f.accuracy) FILTER (WHERE f.counts_for_wpm), 1) AS avg_accuracy,
            COUNT(*) FILTER (WHERE NOT f.is_race) AS sessions,
            COUNT(*) FILTER (WHERE f.is_race) AS races,
            COUNT(*) FILTER (WHERE f.won) AS wins
        FROM filtered AS f
        GROUP BY f.user_id
    ),
    ranked AS (
        SELECT
            RANK() OVER (ORDER BY p.best_wpm DESC, p.avg_accuracy DESC) AS rank,
            u.username::TEXT AS username,
            u.display_name::TEXT AS display_name,
            p.best_wpm,
            p.avg_wpm,
            p.avg_accuracy,
            p.sessions,
            p.races,
            p.wins,
            p.user_id = (SELECT auth.uid()) AS is_self
        FROM per_player AS p
        JOIN public.users AS u ON u.id = p.user_id AND u.is_active
        WHERE p.best_wpm IS NOT NULL
    )
    SELECT r.rank, r.username, r.display_name, r.best_wpm, r.avg_wpm,
           r.avg_accuracy, r.sessions, r.races, r.wins, r.is_self
    FROM ranked AS r
    WHERE r.rank <= GREATEST(1, LEAST(p_limit, 100)) OR r.is_self
    ORDER BY r.rank, r.username;
$$;

REVOKE ALL ON FUNCTION app_private.leaderboard(TEXT, TEXT, INTEGER) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION app_private.leaderboard(TEXT, TEXT, INTEGER) TO authenticated;

NOTIFY pgrst, 'reload schema';

COMMIT;
